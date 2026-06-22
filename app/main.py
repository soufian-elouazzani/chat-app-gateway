import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import admin, auth, health, messages, sessions, tasks
from app.core.config import settings
from app.core.security import hash_password
from app.core.store import store
from app.db.repository import DatabaseStore
from app.services.redis_store import redis_store
from app.services.task_queue import task_queue

LOGGER = logging.getLogger(__name__)

app = FastAPI(title="Chat App Gateway", version="0.3.0")

if settings.cors_origins == ["*"]:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=False,
        allow_methods=["*"],
        allow_headers=["*"],
    )
else:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

app.include_router(health.router)
app.include_router(auth.router)
app.include_router(sessions.router)
app.include_router(messages.router)
app.include_router(tasks.router)
app.include_router(admin.router)


@app.on_event("startup")
async def startup() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s [%(name)s] %(message)s",
    )

    if settings.use_database:
        db_store = DatabaseStore(settings.database_url)
        await db_store.connect()
        store.set_impl(db_store)
        LOGGER.info("Using PostgreSQL for users, sessions, and messages")

    await store.seed_demo_user(hash_password("admin1234"))

    if settings.use_external_worker:
        await redis_store.connect()
        await task_queue.connect()
        LOGGER.info("External worker mode enabled (Redis + RabbitMQ)")


@app.on_event("shutdown")
async def shutdown() -> None:
    if settings.use_external_worker:
        await task_queue.close()
        await redis_store.close()

    if settings.use_database and isinstance(store._impl, DatabaseStore):
        await store._impl.close()


# changes to trigger the github actions workflow