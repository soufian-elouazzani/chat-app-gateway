-- Chat app schema (runs once on first Postgres container start)

CREATE TABLE IF NOT EXISTS users (
    user_id         UUID PRIMARY KEY,
    username        TEXT UNIQUE NOT NULL,
    hashed_password TEXT NOT NULL,
    is_admin        BOOLEAN NOT NULL DEFAULT FALSE,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS chat_sessions (
    session_id  UUID PRIMARY KEY,
    user_id     UUID NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
    title       TEXT NOT NULL DEFAULT 'New chat',
    created_at  TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at  TIMESTAMPTZ
);

CREATE TABLE IF NOT EXISTS messages (
    message_id  UUID PRIMARY KEY,
    session_id  UUID NOT NULL REFERENCES chat_sessions(session_id) ON DELETE CASCADE,
    role        TEXT NOT NULL CHECK (role IN ('user', 'assistant')),
    content     TEXT NOT NULL,
    model       TEXT,
    timestamp   TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    token_count INT
);

CREATE INDEX IF NOT EXISTS idx_messages_session_id ON messages(session_id);
CREATE INDEX IF NOT EXISTS idx_messages_session_timestamp ON messages(session_id, timestamp);

CREATE TABLE IF NOT EXISTS model_configs (
    model_name       TEXT PRIMARY KEY,
    ollama_endpoint  TEXT NOT NULL,
    context_length   INT NOT NULL DEFAULT 4096,
    temperature      DOUBLE PRECISION NOT NULL DEFAULT 0.7
);

INSERT INTO model_configs (model_name, ollama_endpoint) VALUES
    ('llama3', 'http://ollama:11434'),
    ('mistral', 'http://ollama:11434'),
    ('gemma', 'http://ollama:11434'),
    ('qwen2.5', 'http://ollama:11434')
ON CONFLICT (model_name) DO NOTHING;
