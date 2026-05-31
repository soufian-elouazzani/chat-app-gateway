from uuid import UUID

from fastapi import APIRouter, BackgroundTasks, Depends, status

from app.core.security import get_current_user
from app.core.store import UserRecord
from app.schemas.chat import MessageResponse, SendMessageRequest, TaskResponse
from app.services.gateway import list_messages, send_message

router = APIRouter(tags=["messages"])


@router.get("/sessions/{session_id}/messages", response_model=list[MessageResponse])
async def read_messages(
    session_id: UUID,
    current_user: UserRecord = Depends(get_current_user),
) -> list[MessageResponse]:
    return await list_messages(current_user, session_id)


@router.post("/sessions/{session_id}/messages", response_model=TaskResponse, status_code=status.HTTP_202_ACCEPTED)
async def write_message(
    session_id: UUID,
    payload: SendMessageRequest,
    background_tasks: BackgroundTasks,
    current_user: UserRecord = Depends(get_current_user),
) -> TaskResponse:
    return await send_message(current_user, session_id, payload, background_tasks)
