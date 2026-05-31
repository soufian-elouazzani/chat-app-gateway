from fastapi import APIRouter, status

from app.schemas.auth import LoginRequest, LoginResponse, RegisterRequest, UserResponse
from app.services.gateway import login_user, register_user

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/register", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
async def register(payload: RegisterRequest) -> UserResponse:
    return await register_user(payload)


@router.post("/login", response_model=LoginResponse)
async def login(payload: LoginRequest) -> LoginResponse:
    return await login_user(payload.username, payload.password)
