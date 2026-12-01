from typing import Annotated, Any, Literal, TypedDict

from typing_extensions import NotRequired


def merge_dict(existing: dict[str, Any], incoming: dict[str, Any]) -> dict[str, Any]:
    result = dict(existing or {})
    result.update(incoming or {})
    return result


class WorkflowState(TypedDict):
    sender: str
    subject: str
    message: str
    valid: NotRequired[bool]
    classification: NotRequired[dict[str, Any]]
    sentiment: NotRequired[dict[str, Any]]
    priority: NotRequired[dict[str, Any]]
    routing: NotRequired[dict[str, Any]]
    knowledge: NotRequired[dict[str, Any]]
    response: NotRequired[dict[str, Any]]
    supervisor: NotRequired[dict[str, Any]]
    errors: NotRequired[list[dict[str, str]]]
    db: NotRequired[Any]
    request_id: NotRequired[str | None]
    organization_id: NotRequired[str | None]
    _analysis: NotRequired[dict[str, Any]]
