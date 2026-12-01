import os

from app.rag import RagStore, clean_text, embed_texts, split_text


def test_text_cleaning_and_chunking(monkeypatch):
    monkeypatch.setenv("RAG_CHUNK_SIZE", "20")
    monkeypatch.setenv("RAG_CHUNK_OVERLAP", "5")
    chunks = split_text("  First   line\r\nsecond line\r\nthird line  ")
    assert chunks
    assert all(chunk.text.strip() for chunk in chunks)
    assert clean_text(" A  \r\n B ") == "A\nB"


def test_mock_embeddings_are_deterministic():
    first = embed_texts(["refund policy"])
    second = embed_texts(["refund policy"])
    assert first == second
    assert len(first[0]) == 384


def test_rag_store_organization_filter(tmp_path, monkeypatch):
    monkeypatch.setenv("CHROMA_PERSIST_DIRECTORY", str(tmp_path))
    monkeypatch.setenv("EMBEDDING_PROVIDER", "mock")
    monkeypatch.setenv("RAG_TOP_K", "5")
    monkeypatch.setenv("RAG_SIMILARITY_THRESHOLD", "-1")
    store = RagStore()
    chunks = split_text("Employees receive 20 days of annual leave.", chunk_size=100)
    store.add_document(
        "doc-a",
        "org-a",
        "hr-policy.txt",
        chunks,
    )
    found = store.search("How much annual leave is available?", "org-a")
    missing = store.search("How much annual leave is available?", "org-b")
    assert found["rag_used"] is True
    assert found["document_ids"] == ["doc-a"]
    assert missing["rag_used"] is False
    store.delete_document("doc-a")
