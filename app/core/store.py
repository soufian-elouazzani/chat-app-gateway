from __future__ import annotations

import asyncio
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Literal
from uuid import UUID, uuid4

from fastapi import HTTPException, status


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


@dataclass
class UserRecord:
    user_id: UUID
    username: str
    hashed_password: str
    is_admin: bool = False
    created_at: datetime = field(default_factory=utc_now)


@dataclass
class SessionRecord:
    session_id: UUID
    user_id: UUID
    title: str
    created_at: datetime = field(default_factory=utc_now)
    updated_at: datetime | None = None


@dataclass
class MessageRecord:
    message_id: UUID
    session_id: UUID
    role: Literal["user", "assistant"]
    content: str
    timestamp: datetime = field(default_factory=utc_now)
    model: str | None = None
    token_count: int | None = None


@dataclass
class TaskRecord:
    task_id: UUID
    session_id: UUID
    user_id: UUID
    prompt: str
    model: str
    status: Literal["pending", "completed", "failed"] = "pending"
    result: dict | None = None
    error: str | None = None
    created_at: datetime = field(default_factory=utc_now)
    updated_at: datetime = field(default_factory=utc_now)


class GatewayStore:
    def __init__(self) -> None:
        self.users_by_id: dict[UUID, UserRecord] = {}
        self.users_by_username: dict[str, UUID] = {}
        self.sessions_by_id: dict[UUID, SessionRecord] = {}
        self.messages_by_session: dict[UUID, list[MessageRecord]] = defaultdict(list)
        self.tasks_by_id: dict[UUID, TaskRecord] = {}
        self.model_names = ["llama3", "mistral", "gemma", "qwen2.5"]
        self.cache_by_user: dict[UUID, dict[str, object]] = defaultdict(dict)
        self.lock = asyncio.Lock()

    async def seed_demo_user(self, hashed_password: str) -> None:
        if self.users_by_username:
            return

        await self.create_user("admin", hashed_password, True)

    async def create_user(self, username: str, hashed_password: str, is_admin: bool) -> UserRecord:
        async with self.lock:
            if username in self.users_by_username:
                raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Username already exists")

            user = UserRecord(
                user_id=uuid4(),
                username=username,
                hashed_password=hashed_password,
                is_admin=is_admin,
            )
            self.users_by_id[user.user_id] = user
            self.users_by_username[username] = user.user_id
            return user

    async def get_user(self, user_id: UUID) -> UserRecord:
        async with self.lock:
            user = self.users_by_id.get(user_id)

        if user is None:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User not found")

        return user

    async def get_user_by_username(self, username: str) -> UserRecord:
        async with self.lock:
            user_id = self.users_by_username.get(username)
            if user_id is None:
                raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid credentials")

            return self.users_by_id[user_id]

    async def create_session(self, user_id: UUID, title: str | None) -> SessionRecord:
        async with self.lock:
            session = SessionRecord(session_id=uuid4(), user_id=user_id, title=title or "New chat")
            self.sessions_by_id[session.session_id] = session
            self.messages_by_session[session.session_id] = []
            return session

    async def get_session(self, session_id: UUID) -> SessionRecord:
        async with self.lock:
            session = self.sessions_by_id.get(session_id)

        if session is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Session not found")

        return session

    async def list_sessions(self, user_id: UUID) -> list[SessionRecord]:
        async with self.lock:
            return [session for session in self.sessions_by_id.values() if session.user_id == user_id]

    async def add_message(self, message: MessageRecord) -> None:
        async with self.lock:
            self.messages_by_session[message.session_id].append(message)
            session = self.sessions_by_id.get(message.session_id)
            if session is not None:
                session.updated_at = message.timestamp

    async def list_messages(self, session_id: UUID) -> list[MessageRecord]:
        async with self.lock:
            return list(self.messages_by_session.get(session_id, []))

    async def create_task(self, task: TaskRecord) -> None:
        async with self.lock:
            self.tasks_by_id[task.task_id] = task

    async def get_task(self, task_id: UUID) -> TaskRecord:
        async with self.lock:
            task = self.tasks_by_id.get(task_id)

        if task is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Task not found")

        return task

    async def complete_task(self, task_id: UUID, result: dict | None) -> TaskRecord:
        async with self.lock:
            task = self.tasks_by_id.get(task_id)
            if task is None:
                raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Task not found")

            task.status = "completed"
            task.result = result
            task.error = None
            task.updated_at = utc_now()
            return task

    async def clear_user_cache(self, user_id: UUID) -> None:
        async with self.lock:
            self.cache_by_user.pop(user_id, None)


class _StoreProxy:
    """Allows swapping the active store implementation at startup."""

    def __init__(self) -> None:
        self._impl: GatewayStore | object = GatewayStore()

    def set_impl(self, impl: object) -> None:
        self._impl = impl

    def __getattr__(self, name: str):
        return getattr(self._impl, name)


store = _StoreProxy()
