import os
from typing import Any

from .legacy import AIProviderError, _gemini_analysis, _mock_analysis


def classification_agent(state: dict[str, Any]) -> dict[str, Any]:
    provider = os.getenv("AI_PROVIDER", "mock").strip().lower()
    if provider == "mock":
        analysis = _mock_analysis(state["subject"], state["message"])
        model = None
    elif provider == "gemini":
        analysis, model = _gemini_analysis(
            state["sender"], state["subject"], state["message"]
        )
    else:
        raise AIProviderError(
            f"Unsupported AI_PROVIDER '{provider}'. Choose 'gemini' or 'mock'.",
            status_code=503,
        )
    provider_metadata = {"provider": provider, "mock": provider == "mock"}
    if model:
        provider_metadata["model"] = model
    return {
        "classification": {
            "intent": analysis.intent,
            "confidence": analysis.confidence,
            "provider": provider_metadata,
        },
        "_analysis": analysis.model_dump(),
    }
