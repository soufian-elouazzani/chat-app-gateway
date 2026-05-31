from fastapi import APIRouter

router = APIRouter(tags=["health"])


@router.get("/")
async def root() -> dict[str, str]:
    return {"service": "chat-app-gateway", "status": "running"}


@router.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}
