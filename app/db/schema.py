from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    MetaData,
    String,
    Table,
    Text,
)
from sqlalchemy.dialects.postgresql import UUID

metadata = MetaData()

users_table = Table(
    "users",
    metadata,
    Column("user_id", UUID(as_uuid=True), primary_key=True),
    Column("username", String, unique=True, nullable=False),
    Column("hashed_password", Text, nullable=False),
    Column("is_admin", Boolean, nullable=False, default=False),
    Column("created_at", DateTime(timezone=True), nullable=False),
)

chat_sessions_table = Table(
    "chat_sessions",
    metadata,
    Column("session_id", UUID(as_uuid=True), primary_key=True),
    Column("user_id", UUID(as_uuid=True), ForeignKey("users.user_id", ondelete="CASCADE"), nullable=False),
    Column("title", String, nullable=False),
    Column("created_at", DateTime(timezone=True), nullable=False),
    Column("updated_at", DateTime(timezone=True)),
)

messages_table = Table(
    "messages",
    metadata,
    Column("message_id", UUID(as_uuid=True), primary_key=True),
    Column(
        "session_id",
        UUID(as_uuid=True),
        ForeignKey("chat_sessions.session_id", ondelete="CASCADE"),
        nullable=False,
    ),
    Column("role", String, nullable=False),
    Column("content", Text, nullable=False),
    Column("model", String),
    Column("timestamp", DateTime(timezone=True), nullable=False),
    Column("token_count", Integer),
)

model_configs_table = Table(
    "model_configs",
    metadata,
    Column("model_name", String, primary_key=True),
    Column("ollama_endpoint", String, nullable=False),
    Column("context_length", Integer, nullable=False, default=4096),
    Column("temperature", Float, nullable=False, default=0.7),
)

DEFAULT_MODEL_NAMES = ["llama3", "mistral", "gemma", "qwen2.5"]
