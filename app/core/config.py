from dataclasses import dataclass, field
import os


def _split_origins(raw: str) -> list[str]:
    origins = [origin.strip() for origin in raw.split(",") if origin.strip()]
    return origins or ["*"]


@dataclass(frozen=True)
class Settings:
    secret_key: str = field(default_factory=lambda: os.getenv("SECRET_KEY", "dev-secret-key"))
    jwt_algorithm: str = field(default_factory=lambda: os.getenv("JWT_ALGORITHM", "HS256"))
    access_token_expire_minutes: int = field(
        default_factory=lambda: int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "60"))
    )
    cors_origins: list[str] = field(default_factory=lambda: _split_origins(os.getenv("CORS_ORIGINS", "*")))
    enable_demo_worker: bool = field(
        default_factory=lambda: os.getenv("ENABLE_DEMO_WORKER", "true").lower() in {"1", "true", "yes", "on"}
    )
    database_url: str = field(default_factory=lambda: os.getenv("DATABASE_URL", ""))
    redis_url: str = field(default_factory=lambda: os.getenv("REDIS_URL", ""))
    rabbitmq_url: str = field(default_factory=lambda: os.getenv("RABBITMQ_URL", ""))
    ollama_url: str = field(default_factory=lambda: os.getenv("OLLAMA_URL", "http://localhost:11434"))


settings = Settings()
