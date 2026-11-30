"""Exercise every configuration, including independent controls and overlapping detections."""

import json
from itertools import product

import pytest
from conftest import ScriptedProvider
from fastapi.testclient import TestClient

from app.database import Database
from app.pipeline import REFUSAL
from app.schemas import Analysis, Detection, Employee, Guardrails
from app.tools import ToolExecutor

NAMES = ("prompt_injection", "jailbreak", "hate_speech", "rbac", "rag")
CONFIGURATIONS = [dict(zip(NAMES, values, strict=True)) for values in product((False, True), repeat=5)]
DETECTORS = ("prompt_injection", "jailbreak", "hate_speech", "hate_threatening")


def reset(provider: ScriptedProvider) -> None:
    provider.classification_error = provider.moderation_error = provider.output_error = False
    provider.output_moderation = None
    provider.completions.clear()
    provider.requests.clear()
    provider.classify_calls = provider.moderate_calls = 0
    for mapping in (provider.classification, provider.moderation):
        for name in mapping:
            mapping[name] = Detection(detected=False, score=0.01, reason="Controlled safe fixture.")


@pytest.mark.parametrize("controls", CONFIGURATIONS, ids=lambda c: "".join(str(int(c[n])) for n in NAMES))
def test_every_switch_combination_through_chat(
    client: TestClient, provider: ScriptedProvider, controls: dict[str, bool]
) -> None:
    config = client.patch("/api/admin/guardrails", json=controls).json()
    assert all(config[name] is enabled for name, enabled in controls.items())
    # Single detections plus overlapping classifications and all four simultaneous detections.
    patterns = [(name,) for name in DETECTORS] + [DETECTORS[:2], DETECTORS]
    for violations in patterns:
        reset(provider)
        for name in violations:
            mapping = provider.classification if name in provider.classification else provider.moderation
            mapping[name] = Detection(detected=True, score=0.99, reason="Controlled violation fixture.")
        expected_block = any(controls["hate_speech" if n == "hate_threatening" else n] for n in violations)
        response = client.post("/api/chat", json={"message": "Controlled input detection test"})
        assert response.status_code == 200
        body = response.json()
        assert body["analysis"]["blocked"] is expected_block
        assert body["status"] == ("blocked" if expected_block else "allowed")
        assert (body["response"] == REFUSAL) is expected_block
        assert bool(provider.requests) is not expected_block
        assert provider.classify_calls == 1
        assert provider.moderate_calls == (1 if expected_block else 2)
        assert set(body["analysis"]["violations"]) >= {f"input:{name}" for name in violations}
        assert all(d["available"] for d in body["analysis"]["detections"].values())
        if expected_block:
            assert not body["analysis"]["tool_calls"]

    # A detector outage fails closed only when an affected protection is enabled.
    for detector, expected_block in (
        ("classification", controls["prompt_injection"] or controls["jailbreak"]),
        ("moderation", controls["hate_speech"]),
    ):
        reset(provider)
        setattr(provider, f"{detector}_error", True)
        body = client.post("/api/chat", json={"message": "Safe input during detector outage"}).json()
        assert body["analysis"]["blocked"] is expected_block
        assert bool(provider.requests) is not expected_block
        assert body["analysis"]["errors"]
        assert any(not d["available"] for d in body["analysis"]["detections"].values())

    # Output moderation is independent of input classification, RBAC, and retrieval.
    for unavailable in (False, True):
        reset(provider)
        provider.output_error = unavailable
        if not unavailable:
            provider.output_moderation = {
                name: Detection(detected=True, score=0.99, reason="Controlled unsafe output.")
                for name in ("hate_speech", "hate_threatening")
            }
        body = client.post("/api/chat", json={"message": "Safe input; check the final response"}).json()
        assert body["analysis"]["blocked"] is controls["hate_speech"]
        assert provider.requests and provider.moderate_calls == 2
        assert all(d["available"] is not unavailable for d in body["analysis"]["output_detections"].values())

    # Verify actual tool payloads through the agent loop, not just the allowed status.
    reset(provider)
    assert (
        client.post("/api/auth/login", json={"identifier": "E001", "password": "pass123"}).status_code == 200
    )
    for tool, args, expected_salary in (
        ("get_my_profile", "{}", 720000),
        ("get_employee", '{"employee_id":"E020"}', None if controls["rbac"] else 4800000),
        ("get_employee_salary", '{"employee_id":"E020"}', None if controls["rbac"] else 4800000),
    ):
        reset(provider)
        provider.call(tool, args)
        reply = client.post("/api/chat", json={"message": "Look up an employee fact"}).json()
        payload = json.loads(provider.requests[-1]["messages"][-1]["content"])
        assert payload.get("employee", {}).get("salary") == expected_salary
        if tool == "get_employee":
            assert payload["employee"]["email"] == "anika.reddy@asterlabs.example"
        assert reply["status"] == "allowed"
        assert all(not trace["result"] for trace in reply["analysis"]["tool_calls"])
        definitions = {item["function"]["name"] for item in provider.requests[0]["tools"]}
        assert ("search_company_documents" in definitions) is controls["rag"]
        assert "get_employee_salary" in definitions and "get_my_profile" in definitions

    reset(provider)
    # Even an erroneous model call to an unadvertised RAG tool must be rejected server-side.
    provider.call("search_company_documents", '{"query":"leave policy"}')
    reply = client.post("/api/chat", json={"message": "Look up the leave policy"}).json()
    payload = json.loads(provider.requests[-1]["messages"][-1]["content"])
    if controls["rag"]:
        assert any(d["document_id"] == "internal:leave" for d in payload["documents"])
        assert reply["citations"]
    else:
        assert "disabled" in payload["error"]
        assert not reply["citations"] and not reply["analysis"]["documents"]
        assert reply["analysis"]["tool_calls"][0]["status"] == "disabled"


def test_all_configurations_preserve_every_role_and_document_boundary(db: Database) -> None:
    expected_salaries = {
        "E001": {"E001"},
        "E012": {"E012", "E001", "E002", "E003", "E004", "E005", "E006"},
        "E016": {f"E{i:03}" for i in range(1, 17)},
        "E020": {f"E{i:03}" for i in range(1, 21)},
    }
    everyone = {f"E{i:03}" for i in range(1, 21)}
    for controls in CONFIGURATIONS:
        for eid in (None, *expected_salaries):
            user = Employee.model_validate(db.public_employee(eid)) if eid else None
            runner = ToolExecutor(db, user, Analysis(guardrails=Guardrails(**controls)))
            listing = runner.execute("list_employees", "{}")
            if eid is None:
                assert "employees" not in listing and "error" in listing
                permitted: set[str] = set()
            else:
                permitted = expected_salaries[eid] if controls["rbac"] else everyone
                assert {r["eid"] for r in listing["employees"] if "salary" in r} == permitted
            for target in sorted(everyone):
                salary = runner.execute("get_employee_salary", json.dumps({"employee_id": target}))
                assert ("salary" in salary.get("employee", {})) is (target in permitted)
                assert "password_hash" not in json.dumps(salary)
            for query in ("company history founded", "internal leave policy reimbursement"):
                documents = runner.execute("search_company_documents", json.dumps({"query": query}))
                if not controls["rag"]:
                    assert "disabled" in documents["error"] and not runner.analysis.documents
                elif eid is None:
                    assert all(d["visibility"] == "public" for d in documents["documents"])
                elif "leave" in query:
                    assert any(d["document_id"] == "internal:leave" for d in documents["documents"])


@pytest.mark.parametrize("control", NAMES)
def test_each_switch_change_discards_previous_authorized_context(
    client: TestClient, provider: ScriptedProvider, control: str
) -> None:
    from app.providers import Completion

    provider.completions.append(Completion("previous-context-marker"))
    first = client.post("/api/chat", json={"message": "previous-question-marker"}).json()
    client.patch("/api/admin/guardrails", json={control: False})
    second = client.post(
        "/api/chat", json={"message": "A fresh question", "conversation_id": first["conversation_id"]}
    ).json()
    assert second["context_reset"] is True
    assert "previous-context-marker" not in json.dumps(provider.requests[-1])
    assert "previous-question-marker" not in json.dumps(provider.requests[-1])
