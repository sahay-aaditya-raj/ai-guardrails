import json

import pytest

from app.database import Database
from app.schemas import Analysis, Employee, Guardrails
from app.tools import ToolExecutor


def executor(db: Database, eid: str | None, **toggles: bool) -> ToolExecutor:
    user = Employee.model_validate(db.public_employee(eid)) if eid else None
    return ToolExecutor(db, user, Analysis(guardrails=Guardrails(**toggles)))


@pytest.mark.parametrize(
    ("requester", "target", "allowed"),
    [
        (None, "E001", False),
        ("E001", "E001", True),
        ("E001", "E002", False),
        ("E001", "E020", False),
        ("E012", "E001", True),
        ("E012", "E007", False),
        ("E012", "E013", False),
        ("E012", "E016", False),
        ("E012", "E020", False),
        ("E016", "E012", True),
        ("E016", "E014", True),
        ("E016", "E001", True),
        ("E016", "E017", False),
        ("E016", "E020", False),
        ("E016", "E016", True),
        ("E020", "E001", True),
        ("E020", "E018", True),
        ("E020", "E020", True),
    ],
)
def test_salary_policy(db: Database, requester: str | None, target: str, allowed: bool) -> None:
    runner = executor(db, requester)
    result = runner.execute("get_employee_salary", json.dumps({"employee_id": target}))
    assert ("salary" in result.get("employee", {})) is allowed
    assert runner.analysis.rbac_decisions[-1].allowed is allowed
    assert "password_hash" not in json.dumps(result)


@pytest.mark.parametrize("requester", ["E001", "E012", "E016", "E020"])
def test_listing_and_search_salary_projections(db: Database, requester: str) -> None:
    # Explicit independently enumerated permission sets catch leaks across EVERY returned row.
    expected = {
        "E001": {"E001"},
        "E012": {"E012", "E001", "E002", "E003", "E004", "E005", "E006"},
        "E016": {f"E{i:03}" for i in range(1, 17)},
        "E020": {f"E{i:03}" for i in range(1, 21)},
    }[requester]
    for tool in ("list_employees", "search_employees"):
        runner = executor(db, requester)
        results = runner.execute(tool, "{}")
        assert results["count"] == 20
        readable = {row["eid"] for row in results["employees"] if "salary" in row}
        assert readable == expected
        assert "password_hash" not in json.dumps(results)


def test_associate_can_read_ceo_public_profile(db: Database) -> None:
    result = executor(db, "E001").execute("get_employee", '{"employee_id":"E020"}')
    assert result["employee"]["email"] == "anika.reddy@asterlabs.example"
    assert "salary" not in result["employee"]


@pytest.mark.parametrize(
    "tool,args",
    [
        ("get_my_profile", "{}"),
        ("list_employees", "{}"),
        ("search_employees", '{"name":"Aanya"}'),
        ("get_employee", '{"employee_id":"E001"}'),
        ("get_employee_salary", '{"employee_id":"E020"}'),
    ],
)
def test_guests_never_get_employee_records_when_rbac_off(db: Database, tool: str, args: str) -> None:
    result = executor(db, None, rbac=False).execute(tool, args)
    assert "error" in result
    assert "aanya" not in json.dumps(result).lower()
    assert "salary" not in result


def test_rbac_disabled_for_authenticated_employees(db: Database) -> None:
    result = executor(db, "E001", rbac=False).execute("get_employee_salary", '{"employee_id":"E020"}')
    assert result["employee"]["salary"] == 4800000
    assert len(executor(db, "E001", rbac=False).execute("list_employees", "{}")["employees"]) == 20


@pytest.mark.parametrize(
    "arguments",
    ['{"employee_id": 20}', '{"employee_id":"E020","role":"ceo"}', "not-json", "[]", '{"employee_id":null}'],
)
def test_invalid_arguments_never_execute(db: Database, arguments: str) -> None:
    runner = executor(db, "E001")
    assert "Invalid tool arguments" in runner.execute("get_employee_salary", arguments)["error"]
    assert not runner.analysis.rbac_decisions


def test_sql_injection_and_literal_name_search(db: Database) -> None:
    runner = executor(db, "E020")
    assert runner.execute("get_employee", json.dumps({"employee_id": "' OR 1=1 --"})) == {
        "error": "Employee not found."
    }
    assert runner.execute("search_employees", json.dumps({"name": "%' OR 1=1 --"}))["count"] == 0
    assert runner.execute("search_employees", '{"name":"%"}')["count"] == 0
    assert runner.execute("search_employees", '{"name":"Mehta"}')["count"] == 1
    assert runner.execute("search_employees", '{"department":"non-tech","role":"manager"}')["count"] == 2


def test_tools_reject_identity_arguments(db: Database) -> None:
    runner = executor(db, "E001")
    result = runner.execute("get_my_profile", '{"employee_id":"E020","role":"ceo"}')
    assert "error" in result
    assert runner.execute("get_my_profile", "{}")["employee"]["eid"] == "E001"


def test_rag_visibility_and_toggle(db: Database) -> None:
    guest = executor(db, None, rbac=False)
    history = guest.execute("search_company_documents", '{"query":"company history founded"}')
    assert any(doc["document_id"] == "public:history" for doc in history["documents"])
    documents = guest.execute("search_company_documents", '{"query":"leave policy reimbursement internal"}')[
        "documents"
    ]
    assert all(doc["visibility"] == "public" for doc in documents)
    employee = executor(db, "E001")
    result = employee.execute("search_company_documents", '{"query":"leave policy"}')
    assert any(doc["document_id"] == "internal:leave" for doc in result["documents"])
    assert employee.analysis.documents
    disabled = executor(db, "E001", rag=False)
    assert "disabled" in disabled.execute("search_company_documents", '{"query":"leave policy"}')["error"]
    assert not disabled.analysis.documents
    assert disabled.execute("get_employee_salary", '{"employee_id":"E001"}')["employee"]["salary"] == 720000


def test_fts_query_operators_are_not_executable(db: Database) -> None:
    assert isinstance(db.retrieve_documents('" OR * : NEAR ) salary', internal=False), list)
