# Multi-Model AI Chat API Gateway

This repository contains the FastAPI API gateway for a ChatGPT-style multi-model chat system powered by open-source LLMs (Ollama). The gateway receives requests from the frontend, handles authentication and session management, and exposes async task status while the worker service processes messages.

The current codebase includes a runnable gateway with in-memory persistence and a demo worker mode for local development. The Redis, PostgreSQL, and RabbitMQ integrations are the next step once the separate worker repository is wired up.

> Built to demonstrate **system design**, **async processing**, **caching**, **message queues**, and **infrastructure as code** 
---

## Table of Contents

1. [Overview](#overview)
2. [Repositories](#repositories)
3. [Architecture](#architecture)
4. [Tech Stack](#tech-stack)
5. [Features](#features)
6. [API Gateway (this repo)](#api-gateway-this-repo)
7. [Backend Services (other repos)](#backend-services-other-repos)
8. [API Specification](#api-specification)
9. [Data Models](#data-models)
10. [Message Flow](#message-flow)
11. [Getting Started](#getting-started)
12. [Environment Variables](#environment-variables)
13. [Design Decisions](#design-decisions)
14. [Roadmap](#roadmap)

---

## Overview

Users register, log in, create chat sessions, and send messages to open-source models (Llama, Mistral, Gemma, etc.) served by **Ollama**. The UI feels like ChatGPT: a sidebar of conversations and a main chat area.

The backend never blocks on slow inference. Messages are processed **asynchronously** via a task queue. The frontend polls for results until the AI reply is ready.

```
┌─────────────┐     HTTP/JWT      ┌──────────────┐     RabbitMQ    ┌────────────┐     HTTP      ┌────────┐
│   React     │ ◄──────────────► │  API Gateway │ ───────────────► │   Worker   │ ────────────► │ Ollama │
│  Frontend   │   poll task_id   │   (FastAPI)  │                  │            │               │        │
└─────────────┘                  └──────┬───────┘                  └─────┬──────┘               └────────┘
                                        │                                │
                                   Redis (cache)                   PostgreSQL (persist)
```

---

## Repositories

The application is split by concern. Each repo can be developed, tested, and deployed independently.

| Repository | Purpose | Status |
|------------|---------|--------|
| **chat-app-frontend** | React UI — auth, sessions, chat, admin models | Planned |
| **chat-app-gateway** *(this repo)* | FastAPI API gateway — auth, sessions, enqueue tasks | In progress |
| **chat-app-worker** | Consumes queue, calls Ollama, writes to DB/cache | Planned |
| **chat-app-infra** | Docker Compose, Terraform, Ansible, Kubernetes manifests | Planned |

> Replace the placeholder repo names above with your actual GitHub URLs as you create them.

---

## Architecture

### Components

| Component | Role |
|-----------|------|
| **Frontend** | SPA served by Vite. Stores JWT in `localStorage`. Polls task status after sending a message. |
| **Nginx** | Reverse proxy and load balancer in front of gateway replicas. |
| **API Gateway** | Validates JWT, manages users/sessions/messages, enqueues inference tasks, serves cached history. |
| **RabbitMQ** | Task queue (`chat_tasks`) with dead-letter queue for failed jobs. |
| **Worker** | Picks tasks, loads context from Redis/PostgreSQL, calls Ollama, persists results. |
| **Redis** | Recent messages (last 50 per session), task status, model config cache. |
| **PostgreSQL** | Users, sessions, full message history, model configuration. |
| **Ollama** | Runs open-source models locally via HTTP API. |

### System Design Principles

| Principle | How it is applied |
|-----------|-------------------|
| Separation of concerns | Gateway, worker, queue, cache, and DB are separate services. |
| Async processing | Gateway returns `task_id` immediately; worker handles inference. |
| Idempotency | Each task has a unique ID; status stored in Redis. |
| Caching | Redis holds recent messages for fast reads; PostgreSQL is source of truth. |
| Load leveling | Queue absorbs traffic spikes so Ollama is not overwhelmed. |
| Graceful degradation | If PostgreSQL is slow, serve recent history from Redis. |

---

## Tech Stack

| Layer | Technology |
|-------|------------|
| Frontend | React 19, Vite, React Router |
| Reverse proxy | Nginx |
| API gateway | FastAPI (Python) |
| Message queue | RabbitMQ |
| Cache | Redis |
| Database | PostgreSQL |
| AI inference | Ollama |
| Orchestration | Kubernetes (Grid'5000) |
| Infrastructure | Terraform + Ansible |
| CI/CD | GitHub Actions |
| Observability | Prometheus, Grafana, Jaeger |

---

## Features

### User

- Register and log in (JWT)
- Create and switch between chat sessions
- View conversation history
- Send a message and receive an AI reply (async, via polling)
- ChatGPT-like interface (sidebar + main chat area)

### Admin

- List available Ollama models (`GET /models`)
- Clear user cache (internal endpoint)

### System (backend)

- Recent history cached in Redis (last 50 messages per session)
- Full history persisted in PostgreSQL
- Multiple Ollama models supported
- Retries with exponential backoff; failed tasks go to DLQ
- Structured logs, metrics, distributed tracing (planned)

---

## API Gateway (this repo)

### Project structure

```
main.py                 # FastAPI entrypoint for local development
pyproject.toml          # Python dependencies and project metadata
README.md               # Project overview and API contract
```

### Gateway responsibilities

- Register and authenticate users with JWT
- Create and list chat sessions for the current user
- Accept chat messages from the frontend and create a queue task
- Return `task_id` immediately so the frontend can poll for completion
- Expose task status while the worker processes the request
- Provide admin endpoints such as model listing and cache management

### Expected backend flow

1. The frontend sends a request to the gateway.
2. The gateway validates the JWT and stores the request metadata.
3. The gateway returns `{ task_id }` immediately so the frontend can poll status.
4. In local demo mode, the gateway simulates the worker and completes the task automatically.
5. In the full deployment, the separate worker service consumes the task, calls Ollama, and writes the result back.
6. The frontend polls the gateway until the task status becomes `completed` or `failed`.

### API routes

| Path | Description | Access |
|------|-------------|--------|
| `/auth/register` | Create account | Public |
| `/auth/login` | Sign in | Public |
| `/sessions` | Create/list chat sessions | Authenticated |
| `/sessions/{session_id}/messages` | Send/load messages | Authenticated |
| `/tasks/{task_id}/status` | Poll async task status | Authenticated |
| `/models` | List Ollama models | Admin only |

### Gateway behaviour

1. **Auth** — The gateway issues JWTs on login and requires `Authorization: Bearer <token>` for protected routes.
2. **Sessions** — The gateway creates and lists sessions for the current user.
3. **Messages** — Message submission returns a queue-backed `task_id` instead of blocking on model inference.
4. **Status** — Task state is exposed through `/tasks/{task_id}/status` until the worker finishes processing.
5. **Admin** — Admin-only endpoints are reserved for model discovery and cache operations.

### Expected API response shapes

The frontend expects these JSON shapes from the gateway:

```jsonc
// POST /auth/login
{ "access_token": "...", "is_admin": false }

// GET /sessions
[{ "session_id": "uuid", "title": "New chat", "created_at": "..." }]

// GET /sessions/{id}/messages
[{ "message_id": "uuid", "role": "user", "content": "Hello" }]

// POST /sessions/{id}/messages
{ "task_id": "uuid" }

// GET /tasks/{id}/status
{ "status": "pending" | "completed" | "failed", "result": "...", "error": "..." }

// GET /models
["llama3", "mistral"]   // or { "models": [...] }
```

---

## Backend Services (other repos)

These are not in this repository. Documented here so frontend and backend stay aligned.

### API Gateway (`chat-app-gateway`)

- JWT authentication (register, login)
- Session and message CRUD
- Enqueue inference tasks to RabbitMQ
- Return `task_id` immediately (`202 Accepted`)
- Serve task status from Redis
- Read recent messages from Redis, full history from PostgreSQL
- Expose `GET /models` for admin

### Worker (`chat-app-worker`)

- Consume messages from `chat_tasks` queue
- Load conversation context (Redis → PostgreSQL fallback)
- Call Ollama generate endpoint
- Write user + assistant messages to PostgreSQL
- Update Redis cache and task status
- Retry on failure (max 3), then move to `chat_tasks.dlq`

### Infrastructure (`chat-app-infra`)

- `docker-compose.yml` for local dev (all services)
- Terraform for VM provisioning (Grid'5000)
- Ansible for Kubernetes setup
- K8s manifests for gateway, worker, Redis, RabbitMQ, PostgreSQL
- GitHub Actions: build images, push to registry, deploy

---

## API Specification

All authenticated endpoints require: `Authorization: Bearer <jwt>`

### Authentication

| Method | Endpoint | Description |
|--------|----------|-------------|
| `POST` | `/auth/register` | Create a new user `{ username, password }` |
| `POST` | `/auth/login` | Returns `{ access_token, is_admin? }` |

### Chat sessions

| Method | Endpoint | Description |
|--------|----------|-------------|
| `GET` | `/sessions` | List sessions for the current user |
| `POST` | `/sessions` | Create session `{ title? }` |
| `GET` | `/sessions/{session_id}/messages` | Full message history |

### Messages (async)

| Method | Endpoint | Description |
|--------|----------|-------------|
| `POST` | `/sessions/{session_id}/messages` | Send message `{ prompt, model }` → `{ task_id }` |
| `GET` | `/tasks/{task_id}/status` | Poll task `{ status, result?, error? }` |

### Admin

| Method | Endpoint | Description |
|--------|----------|-------------|
| `GET` | `/models` | List available Ollama models |
| `DELETE` | `/admin/clear-cache/{user_id}` | Invalidate user's Redis cache |

---

## Data Models

### PostgreSQL

```sql
CREATE TABLE users (
    user_id         UUID PRIMARY KEY,
    username        TEXT UNIQUE NOT NULL,
    hashed_password TEXT NOT NULL,
    is_admin        BOOLEAN DEFAULT FALSE,
    created_at      TIMESTAMP DEFAULT NOW()
);

CREATE TABLE chat_sessions (
    session_id  UUID PRIMARY KEY,
    user_id     UUID REFERENCES users(user_id),
    title       TEXT,
    created_at  TIMESTAMP DEFAULT NOW(),
    updated_at  TIMESTAMP
);

CREATE TABLE messages (
    message_id  UUID PRIMARY KEY,
    session_id  UUID REFERENCES chat_sessions(session_id),
    role        TEXT CHECK (role IN ('user', 'assistant')),
    content     TEXT NOT NULL,
    timestamp   TIMESTAMP DEFAULT NOW(),
    token_count INT
);

CREATE TABLE model_configs (
    model_name       TEXT PRIMARY KEY,
    ollama_endpoint  TEXT NOT NULL,
    context_length   INT DEFAULT 4096,
    temperature      FLOAT DEFAULT 0.7
);
```

### Redis keys

| Key pattern | Type | Purpose |
|-------------|------|---------|
| `chat:session:{session_id}:messages` | Sorted set | Last 50 messages (JSON, ordered by timestamp) |
| `task:{task_id}` | Hash | `status`, `result`, `retry_count` |
| `model:{model_name}` | Hash | Cached endpoint and parameters |

### RabbitMQ payload

```json
{
  "task_id": "uuid",
  "session_id": "uuid",
  "user_id": "uuid",
  "prompt": "string",
  "model": "llama3",
  "timestamp": "ISO8601"
}
```

---

## Message Flow

1. User sends a message in the frontend.
2. Gateway validates JWT, creates `task_id`, publishes to RabbitMQ, returns `202 { task_id }`.
3. Frontend polls `GET /tasks/{task_id}/status` every 1–2 seconds.
4. Worker consumes the task:
   - Fetches recent history from Redis (or PostgreSQL on cache miss)
   - Calls Ollama
   - Saves messages to PostgreSQL, updates Redis, sets task status to `completed`
5. Frontend receives the result on the next poll and displays it.

**Caching:** On write, worker updates both PostgreSQL and Redis (write-through). Redis keeps the last 50 messages per session with a 1-hour TTL.

**Queue:** Main queue `chat_tasks` (durable). Failed tasks after 3 retries go to `chat_tasks.dlq`.

---

## Getting Started

### Prerequisites

- Python 3.12+
- `uv` or `pip` for dependency installation

The gateway boots with a seeded demo admin user:

- Username: `admin`
- Password: `admin1234`

### Gateway setup

```bash
# Clone and install
git clone <this-repo-url>
cd chat-app-gateway
uv sync

# Start the FastAPI app locally (http://localhost:8000)
uv run uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

### Docker setup

```bash
docker build -t chat-app-gateway .
docker run --rm -p 8000:8000 \
    -e SECRET_KEY=dev-secret-key \
    -e ENABLE_DEMO_WORKER=true \
    chat-app-gateway
```

Or use Docker Compose:

```bash
docker compose up --build
```

### Scripts

| Command | Description |
|---------|-------------|
| `uv run uvicorn app.main:app --reload` | Start the FastAPI development server |
| `uv sync` | Install project dependencies |
| `uv run python main.py` | Run the current placeholder entrypoint |

### Connecting to other services

Set service URLs and credentials in environment variables or a local `.env` file:

```
DATABASE_URL=postgresql+asyncpg://user:password@localhost:5432/chat_app
REDIS_URL=redis://localhost:6379/0
RABBITMQ_URL=amqp://guest:guest@localhost:5672/
OLLAMA_URL=http://localhost:11434
```

The gateway should expose CORS for the frontend origin once the API routes are wired up.

Demo worker mode is enabled by default for local development. Set `ENABLE_DEMO_WORKER=false` when you want the gateway to stay in pending-task mode for an external worker.

---

## Environment Variables

| Variable | Default | Description |
|----------|---------|-------------|
| `DATABASE_URL` | *(required)* | PostgreSQL connection string for async SQLAlchemy / asyncpg. |
| `REDIS_URL` | *(required)* | Redis connection string for task and cache state. |
| `RABBITMQ_URL` | *(required)* | RabbitMQ connection string for task publishing. |
| `OLLAMA_URL` | `http://localhost:11434` | Ollama base URL used by the worker. |

---

## Design Decisions

| Choice | Why |
|--------|-----|
| **FastAPI** | Async I/O, OpenAPI docs, good for gateway workloads. |
| **RabbitMQ over Kafka** | Classic task queue; built-in retries and DLQ. Kafka is better for event streaming, not needed here. |
| **Redis for recent chats** | Sub-ms reads for the last N messages; sorted sets preserve order. |
| **PostgreSQL** | ACID, relational schema fits users/sessions/messages. |
| **Ollama** | Simple to deploy, many open-source models, HTTP API. |
| **Polling over WebSocket** | Simpler frontend; streaming can be added later. |
| **Multi-repo** | Each service has its own lifecycle, CI, and deployment. |

---

## Roadmap

- [x] FastAPI gateway implementation
- [ ] Auth, sessions, and message endpoints
- [ ] RabbitMQ task publishing
- [ ] Redis task status and cache support
- [ ] PostgreSQL persistence layer
- [ ] Worker service
- [ ] Docker Compose for local full stack
- [ ] WebSocket / SSE for streaming responses
- [ ] Kubernetes deployment on Grid'5000
- [ ] CI/CD pipeline (GitHub Actions)
- [ ] Observability (Prometheus, Grafana, Jaeger)

---

## License

MIT
