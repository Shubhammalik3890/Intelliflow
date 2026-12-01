from typing import Any


def response_agent(state: dict[str, Any]) -> dict[str, Any]:
    analysis = state.get("_analysis", {})
    knowledge = state.get("knowledge", {})
    chunks = knowledge.get("chunks", [])
    if chunks:
        source_text = "\n\n".join(
            f"[{chunk['filename']} page {chunk['page_number'] or 'unknown'}]\n"
            f"{chunk['text']}"
            for chunk in chunks
        )
        draft = (
            f"{analysis.get('response_draft', '')}\n\n"
            "Company document context used:\n"
            f"{source_text}"
        )
    else:
        draft = analysis.get(
            "response_draft",
            "Thank you for contacting us. Our team will review your request.",
        )
    return {
        "response": {
            "draft": draft,
            "rag_used": knowledge.get("rag_used", False),
            "retrieved_document_ids": knowledge.get("document_ids", []),
            "source_names": knowledge.get("source_names", []),
            "retrieved_chunk_count": knowledge.get("retrieved_chunk_count", 0),
            "rag_status": knowledge.get("status", "not_configured"),
        }
    }
