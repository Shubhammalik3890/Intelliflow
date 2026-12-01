import hashlib
import math
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

from google import genai


@dataclass
class TextChunk:
    chunk_id: str
    text: str
    page_number: int | None


def clean_text(text: str) -> str:
    return "\n".join(
        " ".join(line.split())
        for line in text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
        if line.strip()
    )


def split_text(
    text: str,
    chunk_size: int | None = None,
    overlap: int | None = None,
    page_number: int | None = None,
) -> list[TextChunk]:
    size = chunk_size or int(os.getenv("RAG_CHUNK_SIZE", "1000"))
    overlap = overlap if overlap is not None else int(os.getenv("RAG_CHUNK_OVERLAP", "150"))
    size = max(size, 1)
    overlap = min(max(overlap, 0), size - 1)
    cleaned = clean_text(text)
    chunks: list[TextChunk] = []
    start = 0
    while start < len(cleaned):
        end = min(start + size, len(cleaned))
        chunk_text = cleaned[start:end].strip()
        if chunk_text:
            digest = hashlib.sha256(
                f"{page_number}:{start}:{chunk_text}".encode("utf-8")
            ).hexdigest()[:16]
            chunks.append(TextChunk(digest, chunk_text, page_number))
        if end == len(cleaned):
            break
        start = end - overlap
    return chunks


def _mock_embedding(text: str, dimension: int = 384) -> list[float]:
    values = []
    for index in range(dimension):
        digest = hashlib.sha256(f"{index}:{text}".encode("utf-8")).digest()
        values.append((int.from_bytes(digest[:4], "big") / 2**32) * 2 - 1)
    norm = math.sqrt(sum(value * value for value in values)) or 1
    return [value / norm for value in values]


def embed_texts(texts: Iterable[str]) -> list[list[float]]:
    text_list = list(texts)
    provider = os.getenv("EMBEDDING_PROVIDER", "mock").strip().lower()
    if provider == "mock":
        return [_mock_embedding(text) for text in text_list]
    if provider != "gemini":
        raise RuntimeError(
            f"Unsupported EMBEDDING_PROVIDER '{provider}'. Choose 'gemini' or 'mock'."
        )
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key:
        raise RuntimeError("GEMINI_API_KEY is required for Gemini embeddings.")
    model = os.getenv("EMBEDDING_MODEL", "text-embedding-004").strip()
    if not model:
        raise RuntimeError("EMBEDDING_MODEL must not be empty.")
    response = genai.Client(api_key=api_key).models.embed_content(
        model=model,
        contents=text_list,
    )
    embeddings = getattr(response, "embeddings", None)
    if not embeddings:
        raise RuntimeError("Gemini returned no embeddings.")
    result = []
    for embedding in embeddings:
        values = getattr(embedding, "values", None)
        if values is None:
            raise RuntimeError("Gemini returned an invalid embedding.")
        result.append(list(values))
    return result


class RagStore:
    def __init__(self):
        import chromadb

        directory = Path(
            os.getenv("CHROMA_PERSIST_DIRECTORY", "./chroma")
        ).resolve()
        directory.mkdir(parents=True, exist_ok=True)
        self._client = chromadb.PersistentClient(path=str(directory))
        self._collection = self._client.get_or_create_collection(
            name="intelliflow_documents",
            metadata={"hnsw:space": "cosine"},
        )

    def add_document(
        self,
        document_id: str,
        organization_id: str,
        filename: str,
        chunks: list[TextChunk],
    ) -> int:
        if not chunks:
            return 0
        embeddings = embed_texts(chunk.text for chunk in chunks)
        ids = [f"{document_id}:{chunk.chunk_id}" for chunk in chunks]
        metadatas = [
            {
                "document_id": document_id,
                "organization_id": organization_id,
                "filename": filename,
                "chunk_id": chunk.chunk_id,
                "page_number": chunk.page_number or 0,
            }
            for chunk in chunks
        ]
        self._collection.upsert(
            ids=ids,
            embeddings=embeddings,
            documents=[chunk.text for chunk in chunks],
            metadatas=metadatas,
        )
        return len(chunks)

    def search(
        self,
        query: str,
        organization_id: str,
    ) -> dict:
        embedding = embed_texts([query])[0]
        top_k = max(1, int(os.getenv("RAG_TOP_K", "5")))
        threshold = float(os.getenv("RAG_SIMILARITY_THRESHOLD", "0.35"))
        result = self._collection.query(
            query_embeddings=[embedding],
            n_results=top_k,
            where={"organization_id": organization_id},
            include=["documents", "metadatas", "distances"],
        )
        documents = (result.get("documents") or [[]])[0]
        metadatas = (result.get("metadatas") or [[]])[0]
        distances = (result.get("distances") or [[]])[0]
        chunks = []
        for document, metadata, distance in zip(documents, metadatas, distances):
            similarity = 1 - float(distance)
            if similarity >= threshold:
                chunks.append(
                    {
                        "text": document,
                        "document_id": metadata["document_id"],
                        "filename": metadata["filename"],
                        "chunk_id": metadata["chunk_id"],
                        "page_number": metadata["page_number"] or None,
                        "similarity": round(similarity, 4),
                    }
                )
        unique_document_ids = list(dict.fromkeys(
            chunk["document_id"] for chunk in chunks
        ))
        source_names = list(dict.fromkeys(chunk["filename"] for chunk in chunks))
        return {
            "status": "completed" if chunks else "no_relevant_context",
            "rag_used": bool(chunks),
            "document_ids": unique_document_ids,
            "source_names": source_names,
            "retrieved_chunk_count": len(chunks),
            "chunks": chunks,
        }

    def delete_document(self, document_id: str) -> None:
        existing = self._collection.get(
            where={"document_id": document_id},
        )
        ids = existing.get("ids") or []
        if ids:
            self._collection.delete(ids=ids)
