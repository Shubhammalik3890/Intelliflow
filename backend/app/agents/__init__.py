"""LangGraph-backed IntelliFlow agent workflow with backward-compatible exports."""

from .legacy import (
    AIProviderError,
    AgentState,
    GeminiAnalysis,
    _gemini_analysis,
    _gemini_client,
    _mock_analysis,
)
from . import legacy

genai = legacy.genai
errors = legacy.errors


def process_request(
    sender: str,
    subject: str,
    message: str,
    *,
    db=None,
    request_id: str | None = None,
    organization_id: str | None = None,
) -> dict:
    from .orchestrator import run_workflow

    return run_workflow(
        sender,
        subject,
        message,
        db=db,
        request_id=request_id,
        organization_id=organization_id,
    )

