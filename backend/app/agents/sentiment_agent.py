from typing import Any

from .legacy import AIProviderError


def sentiment_agent(state: dict[str, Any]) -> dict[str, Any]:
    analysis = state.get("_analysis")
    if not analysis:
        raise AIProviderError("Classification data is unavailable.", status_code=500)
    return {
        "sentiment": {
            "sentiment": analysis["sentiment"],
            "explanation": analysis["sentiment_explanation"],
        }
    }
