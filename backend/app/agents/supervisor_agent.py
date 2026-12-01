from typing import Any


def supervisor_agent(state: dict[str, Any]) -> dict[str, Any]:
    text = f"{state.get('subject', '')}\n{state.get('message', '')}".lower()
    sensitive_terms = (
        "refund",
        "payment",
        "approve",
        "approval",
        "delete",
        "terminate",
        "salary",
        "leave",
        "employee record",
    )
    sensitive = any(term in text for term in sensitive_terms)
    priority = state.get("priority", {}).get("priority", "Medium")
    analysis = state.get("_analysis", {})
    missing = analysis.get("missing_information", [])
    return {
        "supervisor": {
            "valid": True,
            "missing_information": missing,
            "approval_required": sensitive
            or priority in {"High", "Critical"}
            or missing,
            "sensitive_action_detected": sensitive,
        }
    }
