import chromadb
from chromadb.config import Settings as ChromaSettings
import os
from backend.config import settings
from typing import List, Dict, Any, Optional


_client: Optional[chromadb.PersistentClient] = None


def get_chroma_client() -> chromadb.PersistentClient:
    global _client
    if _client is None:
        os.makedirs(settings.CHROMA_DB_PATH, exist_ok=True)
        _client = chromadb.PersistentClient(
            path=settings.CHROMA_DB_PATH,
            settings=ChromaSettings(anonymized_telemetry=False)
        )
    return _client


def get_memory_collection():
    client = get_chroma_client()
    return client.get_or_create_collection(
        name="memory_chunks",
        metadata={"hnsw:space": "cosine"}
    )


def add_memory_chunk(
    chunk_id: str,
    user_id: str,
    content: str,
    embedding: List[float],
    metadata: Dict[str, Any]
) -> None:
    collection = get_memory_collection()
    meta = {
        "user_id": user_id,
        "content": content,
        **{k: str(v) for k, v in metadata.items()}
    }
    collection.upsert(
        ids=[chunk_id],
        embeddings=[embedding],
        documents=[content],
        metadatas=[meta]
    )


def search_memory(
    user_id: str,
    query_embedding: List[float],
    top_k: int = 4
) -> List[Dict[str, Any]]:
    collection = get_memory_collection()
    count = collection.count()
    if count == 0:
        return []

    results = collection.query(
        query_embeddings=[query_embedding],
        n_results=min(top_k, count),
        where={"user_id": user_id}
    )

    memories = []
    if results["documents"] and results["documents"][0]:
        for i, doc in enumerate(results["documents"][0]):
            meta = results["metadatas"][0][i] if results["metadatas"] else {}
            distance = results["distances"][0][i] if results["distances"] else 1.0
            memories.append({
                "content": doc,
                "metadata": meta,
                "similarity": 1 - distance
            })
    return memories


def delete_user_memories(user_id: str) -> None:
    collection = get_memory_collection()
    results = collection.get(where={"user_id": user_id})
    if results["ids"]:
        collection.delete(ids=results["ids"])


def get_user_memory_count(user_id: str) -> int:
    collection = get_memory_collection()
    results = collection.get(where={"user_id": user_id})
    return len(results["ids"])
