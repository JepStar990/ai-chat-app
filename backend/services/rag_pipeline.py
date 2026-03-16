from typing import List, Dict, Any, Tuple
from backend.config import settings
from backend.services.memory_manager import (
    get_user_profile,
    get_recent_messages,
    retrieve_relevant_memories,
    save_message,
    store_memory_chunk,
    update_user_profile,
    increment_message_count,
    get_message_count,
    get_last_extraction_count,
    update_last_extraction_count,
)
from backend.services.deepseek_client import deepseek_client
import logging

logger = logging.getLogger(__name__)


def build_system_prompt(
    profile: Dict[str, str],
    memories: List[str],
) -> str:
    parts = [
        "You are Mnemo, a thoughtful AI assistant with persistent memory. "
        "You remember the user across conversations and personalize responses accordingly. "
        "Be concise, insightful, and human. Never mention that you are looking at memory unless directly asked."
    ]

    if profile:
        profile_lines = "\n".join(f"- {k}: {v}" for k, v in profile.items())
        parts.append(f"\nWhat I know about this user:\n{profile_lines}")

    if memories:
        mem_lines = "\n".join(f"- {m}" for m in memories)
        parts.append(f"\nRelevant context from past conversations:\n{mem_lines}")

    return "\n".join(parts)


async def run_chat_pipeline(
    user_id: str,
    user_message: str,
    reasoning_mode: bool = False,
) -> Dict[str, Any]:
    """
    Full pipeline:
    1. Retrieve memory
    2. Build prompt
    3. Call DeepSeek
    4. Save messages
    5. Extract + store new memory (async, non-blocking to response)
    """

    # 1. Retrieve memory
    profile = get_user_profile(user_id)
    memories = retrieve_relevant_memories(user_id, user_message)
    history = get_recent_messages(user_id, limit=settings.CONVERSATION_HISTORY_LIMIT)

    # 2. Build messages array
    system_prompt = build_system_prompt(profile, memories)
    messages = [{"role": "system", "content": system_prompt}]
    messages.extend(history)
    messages.append({"role": "user", "content": user_message})

    # 3. Call DeepSeek
    result = await deepseek_client.chat(
        messages=messages,
        reasoning=reasoning_mode,
        temperature=0.7,
        max_tokens=2048,
    )

    assistant_response = result["content"]
    model_used = result["model"]
    reasoning_content = result.get("reasoning_content")

    # 4. Save messages
    save_message(user_id, "user", user_message)
    save_message(user_id, "assistant", assistant_response, model=model_used)

    # 5. Update memory (fire-and-forget style, but we await so errors are visible)
    msg_count = increment_message_count(user_id)
    await _maybe_extract_memory(user_id, user_message, assistant_response, msg_count)

    return {
        "response": assistant_response,
        "model": model_used,
        "memory_used": bool(profile or memories),
        "reasoning_content": reasoning_content,
    }


async def _maybe_extract_memory(
    user_id: str,
    user_message: str,
    assistant_response: str,
    current_count: int,
) -> None:
    """Extract memory from every message, do periodic profile summarization."""
    try:
        # Always store the conversation turn as a semantic memory chunk
        conversation_turn = f"User: {user_message}\nAssistant: {assistant_response}"
        
        memory_result = await deepseek_client.extract_memory(conversation_turn)
        
        # Update profile facts
        if memory_result.get("facts"):
            update_user_profile(user_id, memory_result["facts"])

        # Store topics as memory chunks
        if memory_result.get("topics"):
            for topic in memory_result["topics"]:
                if topic.strip():
                    store_memory_chunk(
                        user_id=user_id,
                        content=topic.strip(),
                        memory_type="episodic"
                    )

        # Periodic: every N messages, store a fuller summary
        last_extraction = get_last_extraction_count(user_id)
        if current_count - last_extraction >= settings.MEMORY_EXTRACTION_INTERVAL:
            recent = get_recent_messages(user_id, limit=settings.MEMORY_EXTRACTION_INTERVAL)
            if len(recent) >= 4:
                summary = await deepseek_client.summarize_conversation(recent)
                store_memory_chunk(user_id=user_id, content=summary, memory_type="semantic")
                update_last_extraction_count(user_id, current_count)

    except Exception as e:
        logger.warning(f"Memory extraction error for user {user_id}: {e}")
