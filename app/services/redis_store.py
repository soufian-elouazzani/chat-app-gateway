from __future__ import annotations

import json
import logging
from datetime import datetime
from uuid import UUID

import redis.asyncio as redis

from app.core.config import settings
from app.core.store import MessageRecord, TaskRecord

LOGGER = logging.getLogger(__name__)


class RedisStore:
    def __init__(self, redis_url: str | None = None) -> None:
        self.redis_url = redis_url or settings.redis_url
        self._client: redis.Redis | None = None

    async def connect(self) -> None:
        self._client = redis.from_url(self.redis_url, decode_responses=True)
        await self._client.ping()
        LOGGER.info("Connected to Redis")

    async def close(self) -> None:
        if self._client is not None:
            await self._client.aclose()
            self._client = None

    @property
    def client(self) -> redis.Redis:
        if self._client is None:
            raise RuntimeError("Redis client is not connected")
        return self._client

    def _task_key(self, task_id: UUID) -> str:
        return f"task:{task_id}"

    def _session_key(self, session_id: UUID) -> str:
        return f"chat:session:{session_id}:messages"

    async def create_task(self, task: TaskRecord) -> None:
        await self.client.hset(
            self._task_key(task.task_id),
            mapping={
                "task_id": str(task.task_id),
                "session_id": str(task.session_id),
                "user_id": str(task.user_id),
                "status": task.status,
                "created_at": task.created_at.isoformat(),
                "updated_at": task.updated_at.isoformat(),
            },
        )

    async def get_task(self, task_id: UUID) -> TaskRecord | None:
        data = await self.client.hgetall(self._task_key(task_id))
        if not data:
            return None

        result = json.loads(data["result"]) if data.get("result") else None
        updated_at = datetime.fromisoformat(data.get("updated_at") or data["created_at"])

        return TaskRecord(
            task_id=UUID(data["task_id"]),
            session_id=UUID(data["session_id"]),
            user_id=UUID(data["user_id"]),
            prompt="",
            model="",
            status=data["status"],  # type: ignore[arg-type]
            result=result,
            error=data.get("error") or None,
            created_at=datetime.fromisoformat(data["created_at"]),
            updated_at=updated_at,
        )

    async def append_session_message(self, message: MessageRecord) -> None:
        key = self._session_key(message.session_id)
        payload = json.dumps(
            {
                "message_id": str(message.message_id),
                "session_id": str(message.session_id),
                "role": message.role,
                "content": message.content,
                "timestamp": message.timestamp.isoformat(),
                "model": message.model,
                "token_count": message.token_count,
            }
        )
        score = message.timestamp.timestamp()

        async with self.client.pipeline(transaction=True) as pipe:
            pipe.zadd(key, {payload: score})
            pipe.zremrangebyrank(key, 0, -(settings.session_cache_size + 1))
            pipe.expire(key, settings.session_cache_ttl_seconds)
            await pipe.execute()

    async def list_session_messages(self, session_id: UUID) -> list[MessageRecord]:
        key = self._session_key(session_id)
        raw_messages = await self.client.zrange(key, 0, -1)

        messages: list[MessageRecord] = []
        for raw in raw_messages:
            try:
                data = json.loads(raw)
                messages.append(
                    MessageRecord(
                        message_id=UUID(data["message_id"]),
                        session_id=UUID(data["session_id"]),
                        role=data["role"],
                        content=data["content"],
                        timestamp=datetime.fromisoformat(data["timestamp"]),
                        model=data.get("model"),
                        token_count=data.get("token_count"),
                    )
                )
            except Exception:
                LOGGER.warning("Skipping invalid cached message in %s", key)

        return messages

    async def clear_session_cache(self, session_id: UUID) -> None:
        await self.client.delete(self._session_key(session_id))


redis_store = RedisStore()
