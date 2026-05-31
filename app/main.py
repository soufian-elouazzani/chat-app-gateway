from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import admin, auth, health, messages, sessions, tasks
from app.core.config import settings
from app.core.security import hash_password
from app.core.store import store


app = FastAPI(title="Chat App Gateway", version="0.2.0")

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
async def seed_demo_user() -> None:
    await store.seed_demo_user(hash_password("admin1234"))
