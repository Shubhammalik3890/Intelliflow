from typing import Any


def knowledge_agent(state: dict[str, Any]) -> dict[str, Any]:
    organization_id = state.get("organization_id")
    if not organization_id:
        return {
            "knowledge": {
                "status": "no_organization",
                "rag_used": False,
                "document_ids": [],
                "source_names": [],
                "retrieved_chunk_count": 0,
                "chunks": [],
            }
        }
    try:
        from ..rag import RagStore

        result = RagStore().search(
            f"{state.get('subject', '')}\n{state.get('message', '')}",
            organization_id,
        )
    except Exception as exc:
        return {
            "knowledge": {
                "status": "retrieval_failed",
                "rag_used": False,
                "document_ids": [],
                "source_names": [],
                "retrieved_chunk_count": 0,
                "chunks": [],
                "error": str(exc),
            }
        }
    return {"knowledge": result}
