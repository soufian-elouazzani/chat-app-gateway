from uuid import UUID

from fastapi import APIRouter, Depends

from app.core.security import get_current_user
from app.core.store import UserRecord
from app.schemas.chat import TaskResponse
from app.services.gateway import get_task_status

router = APIRouter(tags=["tasks"])


@router.get("/tasks/{task_id}/status", response_model=TaskResponse)
async def read_task_status(task_id: UUID, current_user: UserRecord = Depends(get_current_user)) -> TaskResponse:
    return await get_task_status(current_user, task_id)
