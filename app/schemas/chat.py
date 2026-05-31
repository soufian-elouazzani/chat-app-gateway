from datetime import datetime

from pydantic import BaseModel, Field


class CreateSessionRequest(BaseModel):
    title: str | None = Field(default=None, max_length=200)


class SendMessageRequest(BaseModel):
    prompt: str = Field(min_length=1, max_length=10_000)
    model: str = Field(default="llama3", min_length=1, max_length=100)


class SessionResponse(BaseModel):
    session_id: str
    title: str
    created_at: datetime
    updated_at: datetime | None


class MessageResponse(BaseModel):
    message_id: str
    session_id: str
    role: str
    content: str
    timestamp: datetime
    model: str | None = None
    token_count: int | None = None


class TaskResponse(BaseModel):
    task_id: str
    session_id: str
    user_id: str
    status: str
    result: dict | None = None
    error: str | None = None
    created_at: datetime
    updated_at: datetime
