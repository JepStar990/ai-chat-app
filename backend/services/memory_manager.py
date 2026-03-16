import uuid
import json
import logging
from datetime import datetime
from typing import List, Dict, Any, Tuple, Optional

from backend.config import settings
from backend.database.sqlite import get_db
from backend.memory.chroma_store import (
    add_memory_chunk, search_memory, get_user_memory_count
)
from backend.memory.embeddings import embed_text

logger = logging.getLogger(__name__)


# ── Profile memory (SQLite) ─────────────────────────────────────────────────

def get_user_profile(user_id: str) -> Dict[str, str]:
    with get_db() as conn:
        rows = conn.execute(
            "SELECT key, value FROM user_profiles WHERE user_id = ?",
            (user_id,)
        ).fetchall()
    return {row["key"]: row["value"] for row in rows}


def upsert_profile_fact(user_id: str, key: str, value: str) -> None:
    fact_id = str(uuid.uuid4())
    with get_db() as conn:
        conn.execute("""
            INSERT INTO user_profiles (id, user_id, key, value, updated_at)
            VALUES (?, ?, ?, ?, datetime('now'))
            ON CONFLICT(user_id, key) DO UPDATE SET
                value = excluded.value,
                updated_at = excluded.updated_at
        """, (fact_id, user_id, key, value))


def update_user_profile(user_id: str, facts: Dict[str, str]) -> None:
    for key, value in facts.items():
        if key and value:
            upsert_profile_fact(user_id, key[:100], value[:500])


# ── Conversation history (SQLite) ────────────────────────────────────────────

def save_message(user_id: str, role: str, content: str, model: Optional[str] = None) -> str:
    msg_id = str(uuid.uuid4())
    with get_db() as conn:
        conn.execute("""
            INSERT INTO conversations (id, user_id, role, content, model, created_at)
            VALUES (?, ?, ?, ?, ?, datetime('now'))
        """, (msg_id, user_id, role, content, model))
    return msg_id


def get_recent_messages(user_id: str, limit: int = None) -> List[Dict[str, str]]:
    limit = limit or settings.CONVERSATION_HISTORY_LIMIT
    with get_db() as conn:
        rows = conn.execute("""
            SELECT role, content FROM conversations
            WHERE user_id = ?
            ORDER BY created_at DESC
            LIMIT ?
        """, (user_id, limit)).fetchall()
    return [{"role": r["role"], "content": r["content"]} for r in reversed(rows)]


def get_message_count(user_id: str) -> int:
    with get_db() as conn:
        row = conn.execute(
            "SELECT count FROM message_counts WHERE user_id = ?", (user_id,)
        ).fetchone()
    return row["count"] if row else 0


def increment_message_count(user_id: str) -> int:
    with get_db() as conn:
        conn.execute("""
            INSERT INTO message_counts (user_id, count, last_extraction_at)
            VALUES (?, 1, 0)
            ON CONFLICT(user_id) DO UPDATE SET count = count + 1
        """, (user_id,))
        row = conn.execute(
            "SELECT count FROM message_counts WHERE user_id = ?", (user_id,)
        ).fetchone()
    return row["count"]


def get_last_extraction_count(user_id: str) -> int:
    with get_db() as conn:
        row = conn.execute(
            "SELECT last_extraction_at FROM message_counts WHERE user_id = ?", (user_id,)
        ).fetchone()
    return row["last_extraction_at"] if row else 0


def update_last_extraction_count(user_id: str, count: int) -> None:
    with get_db() as conn:
        conn.execute("""
            INSERT INTO message_counts (user_id, count, last_extraction_at)
            VALUES (?, 0, ?)
            ON CONFLICT(user_id) DO UPDATE SET last_extraction_at = ?
        """, (user_id, count, count))


def clear_user_history(user_id: str) -> None:
    with get_db() as conn:
        conn.execute("DELETE FROM conversations WHERE user_id = ?", (user_id,))


# ── Semantic memory (ChromaDB) ───────────────────────────────────────────────

def store_memory_chunk(user_id: str, content: str, memory_type: str = "episodic") -> None:
    chunk_id = str(uuid.uuid4())
    embedding = embed_text(content)
    add_memory_chunk(
        chunk_id=chunk_id,
        user_id=user_id,
        content=content,
        embedding=embedding,
        metadata={
            "type": memory_type,
            "timestamp": datetime.utcnow().isoformat()
        }
    )


def retrieve_relevant_memories(user_id: str, query: str) -> List[str]:
    query_embedding = embed_text(query)
    results = search_memory(user_id, query_embedding, top_k=settings.MEMORY_TOP_K)

    # Filter by similarity threshold
    relevant = [r["content"] for r in results if r["similarity"] > 0.35]
    return relevant


def get_memory_snapshot(user_id: str) -> Dict[str, Any]:
    return {
        "profile": get_user_profile(user_id),
        "vector_count": get_user_memory_count(user_id),
        "message_count": get_message_count(user_id)
    }
