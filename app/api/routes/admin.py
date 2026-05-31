from uuid import UUID

from fastapi import APIRouter, Depends

from app.core.security import get_current_user
from app.core.store import UserRecord
from app.schemas.admin import ModelsResponse
from app.services.gateway import clear_user_cache, list_models

router = APIRouter(tags=["admin"])


@router.get("/models", response_model=ModelsResponse)
async def read_models(current_user: UserRecord = Depends(get_current_user)) -> ModelsResponse:
    return await list_models(current_user)


@router.delete("/admin/clear-cache/{user_id}")
async def delete_cache(user_id: UUID, current_user: UserRecord = Depends(get_current_user)) -> dict[str, str]:
    return await clear_user_cache(current_user, user_id)
