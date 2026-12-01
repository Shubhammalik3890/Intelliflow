from typing import Any
import os


def routing_agent(state: dict[str, Any]) -> dict[str, Any]:
    analysis = state.get("_analysis", {})
    configurable = os.getenv(
        "ROUTING_RULES",
        "Finance,Human Resources,Technical Support,Customer Support,General",
    )
    allowed = {item.strip() for item in configurable.split(",") if item.strip()}
    department = analysis.get("department", "General")
    if department not in allowed:
        department = "General"
    return {"routing": {"department": department, "rule": "AI classification"}}
