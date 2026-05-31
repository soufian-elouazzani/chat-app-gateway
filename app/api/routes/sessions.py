from fastapi import APIRouter, Depends, status

from app.core.security import get_current_user
from app.core.store import UserRecord
from app.schemas.chat import CreateSessionRequest, SessionResponse
from app.services.gateway import create_session, list_sessions

router = APIRouter(prefix="/sessions", tags=["sessions"])


@router.get("", response_model=list[SessionResponse])
async def read_sessions(current_user: UserRecord = Depends(get_current_user)) -> list[SessionResponse]:
    return await list_sessions(current_user)


@router.post("", response_model=SessionResponse, status_code=status.HTTP_201_CREATED)
async def write_session(
    payload: CreateSessionRequest,
    current_user: UserRecord = Depends(get_current_user),
) -> SessionResponse:
    return await create_session(current_user, payload)
