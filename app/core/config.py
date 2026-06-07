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
    chat_queue: str = field(default_factory=lambda: os.getenv("CHAT_QUEUE", "chat_tasks"))
    chat_dlq: str = field(default_factory=lambda: os.getenv("CHAT_DLQ", "chat_tasks.dlq"))
    session_cache_size: int = field(default_factory=lambda: int(os.getenv("SESSION_CACHE_SIZE", "50")))
    session_cache_ttl_seconds: int = field(
        default_factory=lambda: int(os.getenv("SESSION_CACHE_TTL_SECONDS", "3600"))
    )

    @property
    def use_external_worker(self) -> bool:
        if self.enable_demo_worker:
            return False
        return bool(self.redis_url and self.rabbitmq_url)

    @property
    def use_database(self) -> bool:
        return bool(self.database_url)


settings = Settings()
