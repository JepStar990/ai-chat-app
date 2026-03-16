from fastapi import APIRouter, HTTPException, Depends
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials

from backend.database.models import ChatRequest, ChatResponse, MemorySnapshot
from backend.routes.auth import get_current_user
from backend.services.rag_pipeline import run_chat_pipeline
from backend.services.memory_manager import (
    get_memory_snapshot,
    get_recent_messages,
    clear_user_history,
)
from backend.memory.chroma_store import delete_user_memories

router = APIRouter(prefix="/chat", tags=["chat"])


@router.post("/message", response_model=ChatResponse)
async def send_message(
    body: ChatRequest,
    current_user: dict = Depends(get_current_user),
):
    if not body.message.strip():
        raise HTTPException(status_code=400, detail="Message cannot be empty")

    if len(body.message) > 8000:
        raise HTTPException(status_code=400, detail="Message too long (max 8000 chars)")

    user_id = current_user["user_id"]

    try:
        result = await run_chat_pipeline(
            user_id=user_id,
            user_message=body.message.strip(),
            reasoning_mode=body.reasoning_mode,
        )
        return ChatResponse(**result)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Chat error: {str(e)}")


@router.get("/history")
async def get_history(
    limit: int = 50,
    current_user: dict = Depends(get_current_user),
):
    user_id = current_user["user_id"]
    messages = get_recent_messages(user_id, limit=limit)
    return {"messages": messages, "count": len(messages)}


@router.get("/memory", response_model=MemorySnapshot)
async def get_memory(
    current_user: dict = Depends(get_current_user),
):
    user_id = current_user["user_id"]
    snapshot = get_memory_snapshot(user_id)
    return MemorySnapshot(
        facts=list(snapshot["profile"].values()),
        topics=[],
        profile=snapshot["profile"],
    )


@router.delete("/memory")
async def clear_memory(
    current_user: dict = Depends(get_current_user),
):
    user_id = current_user["user_id"]
    delete_user_memories(user_id)
    clear_user_history(user_id)
    return {"message": "Memory and history cleared"}
