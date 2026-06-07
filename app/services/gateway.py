from __future__ import annotations

import asyncio
from uuid import UUID, uuid4

from fastapi import BackgroundTasks, HTTPException, status

from app.core.config import settings
from app.core.security import create_access_token, hash_password, utc_now, verify_password
from app.core.store import MessageRecord, SessionRecord, TaskRecord, UserRecord, store
from app.schemas.admin import ModelsResponse
from app.schemas.auth import LoginResponse, RegisterRequest, UserResponse
from app.schemas.chat import (
    CreateSessionRequest,
    MessageResponse,
    SendMessageRequest,
    SessionResponse,
    TaskResponse,
)
from app.schemas.task import ChatTaskPayload
from app.services.redis_store import redis_store
from app.services.task_queue import task_queue


def _serialize_user(user: UserRecord) -> UserResponse:
    return UserResponse(
        user_id=str(user.user_id),
        username=user.username,
        is_admin=user.is_admin,
        created_at=user.created_at,
    )


def _serialize_session(session: SessionRecord) -> SessionResponse:
    return SessionResponse(
        session_id=str(session.session_id),
        title=session.title,
        created_at=session.created_at,
        updated_at=session.updated_at,
    )


def _serialize_message(message: MessageRecord) -> MessageResponse:
    return MessageResponse(
        message_id=str(message.message_id),
        session_id=str(message.session_id),
        role=message.role,
        content=message.content,
        timestamp=message.timestamp,
        model=message.model,
        token_count=message.token_count,
    )


def _serialize_task(task: TaskRecord) -> TaskResponse:
    return TaskResponse(
        task_id=str(task.task_id),
        session_id=str(task.session_id),
        user_id=str(task.user_id),
        status=task.status,
        result=task.result,
        error=task.error,
        created_at=task.created_at,
        updated_at=task.updated_at,
    )


async def register_user(payload: RegisterRequest) -> UserResponse:
    user = await store.create_user(payload.username, hash_password(payload.password), payload.is_admin)
    return _serialize_user(user)


async def login_user(username: str, password: str) -> LoginResponse:
    user = await store.get_user_by_username(username)
    if not verify_password(password, user.hashed_password):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid credentials")

    access_token = create_access_token(str(user.user_id), user.is_admin)
    return LoginResponse(access_token=access_token, is_admin=user.is_admin)


async def list_sessions(user: UserRecord) -> list[SessionResponse]:
    sessions = await store.list_sessions(user.user_id)
    return [_serialize_session(session) for session in sessions]


async def create_session(user: UserRecord, payload: CreateSessionRequest) -> SessionResponse:
    session = await store.create_session(user.user_id, payload.title)
    return _serialize_session(session)


async def list_messages(user: UserRecord, session_id: UUID) -> list[MessageResponse]:
    session = await store.get_session(session_id)
    if session.user_id != user.user_id and not user.is_admin:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not allowed")

    if settings.use_external_worker:
        messages = await redis_store.list_session_messages(session_id)
        if not messages and settings.use_database:
            messages = await store.list_messages(session_id)
    else:
        messages = await store.list_messages(session_id)

    return [_serialize_message(message) for message in messages]


async def send_message(
    user: UserRecord,
    session_id: UUID,
    payload: SendMessageRequest,
    background_tasks: BackgroundTasks,
) -> TaskResponse:
    session = await store.get_session(session_id)
    if session.user_id != user.user_id and not user.is_admin:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not allowed")

    if payload.model not in store.model_names:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Model is not available")

    user_message = MessageRecord(
        message_id=uuid4(),
        session_id=session_id,
        role="user",
        content=payload.prompt,
        model=payload.model,
    )

    task = TaskRecord(
        task_id=uuid4(),
        session_id=session_id,
        user_id=user.user_id,
        prompt=payload.prompt,
        model=payload.model,
    )

    if settings.use_external_worker:
        if settings.use_database:
            await store.add_message(user_message)
        await redis_store.append_session_message(user_message)
        await redis_store.create_task(task)
        await task_queue.publish_task(
            ChatTaskPayload(
                task_id=task.task_id,
                session_id=task.session_id,
                user_id=task.user_id,
                prompt=task.prompt,
                model=task.model,
                timestamp=task.created_at,
            )
        )
        session.updated_at = user_message.timestamp
    else:
        await store.add_message(user_message)
        await store.create_task(task)

        if settings.enable_demo_worker:
            background_tasks.add_task(_simulate_worker, task.task_id)

    return _serialize_task(task)


async def get_task_status(user: UserRecord, task_id: UUID) -> TaskResponse:
    if settings.use_external_worker:
        task = await redis_store.get_task(task_id)
        if task is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Task not found")
    else:
        task = await store.get_task(task_id)

    if task.user_id != user.user_id and not user.is_admin:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not allowed")

    return _serialize_task(task)


async def list_models(user: UserRecord) -> ModelsResponse:
    if not user.is_admin:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Admin access required")

    return ModelsResponse(models=list(store.model_names))


async def clear_user_cache(user: UserRecord, target_user_id: UUID) -> dict[str, str]:
    if not user.is_admin:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Admin access required")

    if settings.use_external_worker:
        sessions = await store.list_sessions(target_user_id)
        for session in sessions:
            await redis_store.clear_session_cache(session.session_id)

    await store.clear_user_cache(target_user_id)
    return {"status": "cleared", "user_id": str(target_user_id)}


async def _simulate_worker(task_id: UUID) -> None:
    await asyncio.sleep(0.5)
    task = await store.get_task(task_id)
    assistant_message = MessageRecord(
        message_id=uuid4(),
        session_id=task.session_id,
        role="assistant",
        content=f"Demo response for model '{task.model}': received '{task.prompt[:120]}'",
        model=task.model,
    )
    await store.add_message(assistant_message)
    task.status = "completed"
    task.result = {
        "message": _serialize_message(assistant_message).model_dump(mode="json"),
        "provider": "demo-worker",
    }
    task.error = None
    task.updated_at = utc_now()
