from __future__ import annotations

import logging
from uuid import UUID, uuid4

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine

from app.core.store import MessageRecord, SessionRecord, TaskRecord, UserRecord, utc_now
from app.db.schema import (
    DEFAULT_MODEL_NAMES,
    chat_sessions_table,
    messages_table,
    metadata,
    model_configs_table,
    users_table,
)

LOGGER = logging.getLogger(__name__)


class DatabaseStore:
    def __init__(self, database_url: str) -> None:
        self.engine: AsyncEngine = create_async_engine(database_url, pool_pre_ping=True)
        self.tasks_by_id: dict[UUID, TaskRecord] = {}
        self.model_names: list[str] = list(DEFAULT_MODEL_NAMES)

    async def connect(self) -> None:
        async with self.engine.begin() as conn:
            await conn.run_sync(metadata.create_all)
            await conn.execute(
                insert(model_configs_table)
                .values(
                    [
                        {"model_name": name, "ollama_endpoint": "http://ollama:11434"}
                        for name in DEFAULT_MODEL_NAMES
                    ]
                )
                .on_conflict_do_nothing(index_elements=[model_configs_table.c.model_name])
            )

        async with self.engine.connect() as conn:
            rows = (await conn.execute(select(model_configs_table.c.model_name))).all()
            if rows:
                self.model_names = [row.model_name for row in rows]

        LOGGER.info("Connected to PostgreSQL")

    async def close(self) -> None:
        await self.engine.dispose()

    async def seed_demo_user(self, hashed_password: str) -> None:
        async with self.engine.connect() as conn:
            existing = await conn.execute(select(users_table.c.user_id).where(users_table.c.username == "admin"))
            if existing.first() is not None:
                return

        await self.create_user("admin", hashed_password, True)

    async def create_user(self, username: str, hashed_password: str, is_admin: bool) -> UserRecord:
        user = UserRecord(
            user_id=uuid4(),
            username=username,
            hashed_password=hashed_password,
            is_admin=is_admin,
        )

        try:
            async with self.engine.begin() as conn:
                await conn.execute(
                    users_table.insert().values(
                        user_id=user.user_id,
                        username=user.username,
                        hashed_password=user.hashed_password,
                        is_admin=user.is_admin,
                        created_at=user.created_at,
                    )
                )
        except IntegrityError as exc:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Username already exists") from exc

        return user

    async def get_user(self, user_id: UUID) -> UserRecord:
        async with self.engine.connect() as conn:
            row = (
                await conn.execute(select(users_table).where(users_table.c.user_id == user_id))
            ).first()

        if row is None:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User not found")

        return UserRecord(
            user_id=row.user_id,
            username=row.username,
            hashed_password=row.hashed_password,
            is_admin=row.is_admin,
            created_at=row.created_at,
        )

    async def get_user_by_username(self, username: str) -> UserRecord:
        async with self.engine.connect() as conn:
            row = (
                await conn.execute(select(users_table).where(users_table.c.username == username))
            ).first()

        if row is None:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid credentials")

        return UserRecord(
            user_id=row.user_id,
            username=row.username,
            hashed_password=row.hashed_password,
            is_admin=row.is_admin,
            created_at=row.created_at,
        )

    async def create_session(self, user_id: UUID, title: str | None) -> SessionRecord:
        session = SessionRecord(session_id=uuid4(), user_id=user_id, title=title or "New chat")

        async with self.engine.begin() as conn:
            await conn.execute(
                chat_sessions_table.insert().values(
                    session_id=session.session_id,
                    user_id=session.user_id,
                    title=session.title,
                    created_at=session.created_at,
                    updated_at=session.updated_at,
                )
            )

        return session

    async def get_session(self, session_id: UUID) -> SessionRecord:
        async with self.engine.connect() as conn:
            row = (
                await conn.execute(select(chat_sessions_table).where(chat_sessions_table.c.session_id == session_id))
            ).first()

        if row is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Session not found")

        return SessionRecord(
            session_id=row.session_id,
            user_id=row.user_id,
            title=row.title,
            created_at=row.created_at,
            updated_at=row.updated_at,
        )

    async def list_sessions(self, user_id: UUID) -> list[SessionRecord]:
        async with self.engine.connect() as conn:
            rows = (
                await conn.execute(
                    select(chat_sessions_table)
                    .where(chat_sessions_table.c.user_id == user_id)
                    .order_by(chat_sessions_table.c.created_at.desc())
                )
            ).all()

        return [
            SessionRecord(
                session_id=row.session_id,
                user_id=row.user_id,
                title=row.title,
                created_at=row.created_at,
                updated_at=row.updated_at,
            )
            for row in rows
        ]

    async def add_message(self, message: MessageRecord) -> None:
        async with self.engine.begin() as conn:
            await conn.execute(
                messages_table.insert().values(
                    message_id=message.message_id,
                    session_id=message.session_id,
                    role=message.role,
                    content=message.content,
                    model=message.model,
                    timestamp=message.timestamp,
                    token_count=message.token_count,
                )
            )
            await conn.execute(
                chat_sessions_table.update()
                .where(chat_sessions_table.c.session_id == message.session_id)
                .values(updated_at=message.timestamp)
            )

    async def list_messages(self, session_id: UUID) -> list[MessageRecord]:
        async with self.engine.connect() as conn:
            rows = (
                await conn.execute(
                    select(messages_table)
                    .where(messages_table.c.session_id == session_id)
                    .order_by(messages_table.c.timestamp.asc())
                )
            ).all()

        return [
            MessageRecord(
                message_id=row.message_id,
                session_id=row.session_id,
                role=row.role,  # type: ignore[arg-type]
                content=row.content,
                timestamp=row.timestamp,
                model=row.model,
                token_count=row.token_count,
            )
            for row in rows
        ]

    async def create_task(self, task: TaskRecord) -> None:
        self.tasks_by_id[task.task_id] = task

    async def get_task(self, task_id: UUID) -> TaskRecord:
        task = self.tasks_by_id.get(task_id)
        if task is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Task not found")
        return task

    async def complete_task(self, task_id: UUID, result: dict | None) -> TaskRecord:
        task = self.tasks_by_id.get(task_id)
        if task is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Task not found")

        task.status = "completed"
        task.result = result
        task.error = None
        task.updated_at = utc_now()
        return task

    async def clear_user_cache(self, user_id: UUID) -> None:
        return None
