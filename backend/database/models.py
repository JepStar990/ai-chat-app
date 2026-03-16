from pydantic import BaseModel
from typing import Optional
from datetime import datetime


class User(BaseModel):
    id: str
    email: str
    created_at: str
    last_login: Optional[str] = None


class OTPToken(BaseModel):
    id: str
    email: str
    token: str
    expires_at: str
    used: bool = False
    created_at: str


class UserProfile(BaseModel):
    id: str
    user_id: str
    key: str
    value: str
    updated_at: str


class Conversation(BaseModel):
    id: str
    user_id: str
    role: str
    content: str
    model: Optional[str] = None
    created_at: str


class ChatRequest(BaseModel):
    message: str
    reasoning_mode: bool = False


class ChatResponse(BaseModel):
    response: str
    model: str
    memory_used: bool = False
    reasoning_content: Optional[str] = None


class AuthRequest(BaseModel):
    email: str


class OTPVerifyRequest(BaseModel):
    email: str
    otp: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


class MemorySnapshot(BaseModel):
    facts: list[str]
    topics: list[str]
    profile: dict[str, str]
