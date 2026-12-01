from typing import Any


def priority_agent(state: dict[str, Any]) -> dict[str, Any]:
    analysis = state.get("_analysis", {})
    return {
        "priority": {
            "priority": analysis.get("priority", "Medium"),
            "reason": analysis.get(
                "priority_reason",
                "Priority assessed from request type and stated urgency.",
            ),
        }
    }
