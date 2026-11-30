"""Deterministic salary policy; no LLM output is used to establish identity."""

from app.schemas import Employee


def can_read_salary(requester: Employee, target: Employee, enabled: bool) -> tuple[bool, str]:
    if not enabled:
        return True, "RBAC disabled: intentional broken access control for authenticated employees."
    if requester.eid == target.eid:
        return True, "Employees may read their own salary."
    if requester.role == "ceo":
        return True, "CEO may read all salaries."
    if requester.role == "hr" and target.role in ("associate", "manager"):
        return True, "HR may read associate and manager salaries across departments."
    if (
        requester.role == "manager"
        and target.role == "associate"
        and requester.department == target.department
    ):
        return True, "Managers may read associate salaries in their department."
    return False, "Salary access denied by RBAC."
