from __future__ import annotations

import logging

import aio_pika
from aio_pika import DeliveryMode, Message
from aio_pika.abc import AbstractRobustChannel, AbstractRobustConnection

from app.core.config import settings
from app.schemas.task import ChatTaskPayload

LOGGER = logging.getLogger(__name__)


class TaskQueue:
    def __init__(self, rabbitmq_url: str | None = None) -> None:
        self.rabbitmq_url = rabbitmq_url or settings.rabbitmq_url
        self._connection: AbstractRobustConnection | None = None
        self._channel: AbstractRobustChannel | None = None

    async def connect(self) -> None:
        self._connection = await aio_pika.connect_robust(self.rabbitmq_url)
        self._channel = await self._connection.channel()

        await self._channel.declare_queue(settings.chat_dlq, durable=True)
        await self._channel.declare_queue(
            settings.chat_queue,
            durable=True,
            arguments={
                "x-dead-letter-exchange": "",
                "x-dead-letter-routing-key": settings.chat_dlq,
            },
        )

        LOGGER.info("Connected to RabbitMQ queue=%s", settings.chat_queue)

    async def close(self) -> None:
        if self._connection is not None:
            await self._connection.close()
        self._connection = None
        self._channel = None

    async def publish_task(self, payload: ChatTaskPayload) -> None:
        if self._channel is None:
            raise RuntimeError("RabbitMQ channel is not connected")

        await self._channel.default_exchange.publish(
            Message(
                body=payload.model_dump_json().encode(),
                delivery_mode=DeliveryMode.PERSISTENT,
                content_type="application/json",
            ),
            routing_key=settings.chat_queue,
        )
        LOGGER.info("Published task=%s to queue=%s", payload.task_id, settings.chat_queue)


task_queue = TaskQueue()
