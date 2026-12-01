from typing import Any

from langgraph.graph import END, START, StateGraph

from .state import WorkflowState
from .classification_agent import classification_agent
from .sentiment_agent import sentiment_agent
from .priority_agent import priority_agent
from .routing_agent import routing_agent
from .knowledge_agent import knowledge_agent
from .response_agent import response_agent
from .supervisor_agent import supervisor_agent


AGENT_NAMES = (
    "Classification",
    "Sentiment Analysis",
    "Priority Assessment",
    "Department Routing",
    "Knowledge Retrieval",
    "Response Generation",
    "Supervisor",
)


def _record_execution(
    state: dict[str, Any],
    agent_name: str,
    status: str,
    input_data: dict[str, Any],
    output_data: dict[str, Any] | None = None,
    error: str | None = None,
) -> None:
    db = state.get("db")
    request_id = state.get("request_id")
    organization_id = state.get("organization_id")
    if db is None or not request_id or not organization_id:
        return
    from ..models import AgentExecution

    db.add(
        AgentExecution(
            organization_id=organization_id,
            request_id=request_id,
            agent_name=agent_name,
            status=status,
            input_data=input_data,
            output_data=output_data or {},
            error=error,
        )
    )


def _node(agent_name: str, function):
    def execute(state: WorkflowState) -> dict[str, Any]:
        _record_execution(
            state,
            agent_name,
            "Running",
            {
                "subject": state.get("subject"),
                "message": state.get("message"),
            },
        )
        try:
            result = function(dict(state))
            _record_execution(
                state,
                agent_name,
                "Completed",
                {
                    "subject": state.get("subject"),
                    "message": state.get("message"),
                },
                result,
            )
            return result
        except Exception as exc:
            _record_execution(
                state,
                agent_name,
                "Failed",
                {
                    "subject": state.get("subject"),
                    "message": state.get("message"),
                },
                error=str(exc),
            )
            errors = list(state.get("errors", []))
            errors.append({"agent": agent_name, "error": str(exc)})
            return {
                "valid": False,
                "errors": errors,
            }

    return execute


def build_workflow():
    builder = StateGraph(WorkflowState)
    builder.add_node("classification", _node("Classification", classification_agent))
    builder.add_node("sentiment", _node("Sentiment Analysis", sentiment_agent))
    builder.add_node("priority", _node("Priority Assessment", priority_agent))
    builder.add_node("routing", _node("Department Routing", routing_agent))
    builder.add_node("knowledge", _node("Knowledge Retrieval", knowledge_agent))
    builder.add_node("response", _node("Response Generation", response_agent))
    builder.add_node("supervisor", _node("Supervisor", supervisor_agent))

    builder.add_edge(START, "classification")
    builder.add_edge("classification", "sentiment")
    builder.add_edge("sentiment", "priority")
    builder.add_edge("priority", "routing")
    builder.add_edge("routing", "knowledge")
    builder.add_edge("knowledge", "response")
    builder.add_edge("response", "supervisor")
    builder.add_edge("supervisor", END)
    return builder.compile()


_workflow = None


def run_workflow(
    sender: str,
    subject: str,
    message: str,
    *,
    db: Any = None,
    request_id: str | None = None,
    organization_id: str | None = None,
) -> dict[str, Any]:
    global _workflow
    if _workflow is None:
        _workflow = build_workflow()
    state: WorkflowState = {
        "sender": sender,
        "subject": subject,
        "message": message,
        "valid": True,
        "db": db,
        "request_id": request_id,
        "organization_id": organization_id,
        "errors": [],
    }
    try:
        result = _workflow.invoke(state)
    except Exception as exc:
        raise RuntimeError(f"Workflow execution failed: {exc}") from exc

    if not result.get("valid", True):
        from .legacy import AIProviderError

        first_error = result.get("errors", [{}])[0].get("error", "")
        raise AIProviderError(
            first_error or "Agent workflow failed.",
            status_code=502,
        )

    return {
        "sender": sender,
        "subject": subject,
        "message": message,
        "valid": result["valid"],
        "classification": result["classification"],
        "sentiment": result["sentiment"],
        "priority": result["priority"],
        "routing": result["routing"],
        "knowledge": result.get("knowledge", {}),
        "response": result["response"],
        "supervisor": result["supervisor"],
    }
