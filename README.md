# Multi-Agent AI Platform (LangGraph-Powered)

An enterprise-ready, **100% local** multi-agent SaaS platform that orchestrates specialist AI agents using a **LangGraph Directed Acyclic Graph (DAG)** state machine with conditional routing, Redis-backed session memory, and PostgreSQL persistence.

---

## Architecture

```
                ┌──────────────┐
                │   Frontend   │  (Next.js)
                └──────┬───────┘
                       │
                       ▼
            ┌────────────────────┐
            │   FastAPI Gateway   │
            │  Auth + Rate Limit  │
            │  60 req/min via     │
            │  Redis middleware   │
            └──────┬──────────────┘
                   │
   ┌───────────────┼────────────────┐
   ▼               ▼                ▼
Redis Cache   PostgreSQL DB   LangGraph Engine
(sessions)    (users/history) (agents DAG)
                                   │
                                   ▼
                  ┌─────────────── DAG ──────────────────┐
                  │                                       │
                  │  Planner → Research → Reasoning       │
                  │                 │                     │
                  │    ┌────────────┘                     │
                  │    │ should_use_tool()?               │
                  │    ├─── YES → Tool Node ──┐           │
                  │    └─── NO ───────────────┤           │
                  │                           ▼           │
                  │                   Reflection Node     │
                  │                           │           │
                  │                           ▼           │
                  │                      Writer Node      │
                  │                           │           │
                  └──────────────── Final Output ─────────┘
```

### Core Stack

| Component | Technology | Description |
|-----------|------------|-------------|
| **Frontend** | Next.js | User-facing SaaS dashboard |
| **API Gateway** | FastAPI | Auth, routing & middleware |
| **Orchestration** | LangGraph | Stateful DAG execution engine |
| **LLM Backend** | Ollama (Local) | Llama 3 — $0, no API keys |
| **Rate Limiting** | Redis Middleware | 60 req/min per IP |
| **Session Memory** | Redis | Fast key-value session cache |
| **Persistence** | PostgreSQL 15 | User, tenant & history storage |
| **Vector Store (RAG)** | FAISS + Ollama Embeddings | Fully local document retrieval |
| **Observability** | LangSmith | Tracing & monitoring (optional) |

---

## Project Structure

```
Multi-Agent_AI_System/
├── agents/
│   ├── base.py              # Abstract base agent interface
│   ├── planner_agent.py     # Task decomposer (Goal → Steps)
│   ├── research_agent.py    # Information gathering & retrieval
│   ├── reasoning_agent.py   # Chain-of-thought logical analyser
│   ├── tool_agent.py        # Structured math/calc execution
│   ├── reflection_agent.py  # Self-evaluation & output validator
│   ├── writer_agent.py      # Final polished response compiler
│   └── critic_agent.py      # Quality critic (pipeline feedback)
├── tools/
│   ├── __init__.py          # Tool registry
│   ├── search_tool.py       # Web search wrapper
│   └── calculator_tool.py   # AST-based safe math evaluator
├── memory/
│   ├── redis_memory.py      # Redis async client (get/set/lpush/lrange)
│   └── memory_manager.py    # Session storage & history manager
├── vectorstore/
│   ├── local_rag.py         # FAISS vector store + Ollama embeddings
│   ├── faiss_store.py       # Raw FAISS store operations
│   └── rag_pipeline.py      # Full RAG ingest + retrieval pipeline
├── orchestrator/
│   ├── langgraph_graph.py   # ✅ Active: LangGraph DAG + conditional routing
│   ├── langgraph_coordinator.py  # Ollama-backed full coordinator
│   └── agent_coordinator.py # Legacy coordinator (reference only)
├── api/
│   ├── main.py              # FastAPI app: lifespan, middleware, endpoints
│   ├── auth.py              # X-API-Key header validator
│   ├── middleware.py        # RateLimitMiddleware + RequestLoggingMiddleware
│   └── langgraph_api.py     # Secondary API on port 8001
├── config/
│   └── settings.py          # Pydantic settings — env vars & defaults
├── observability/
│   └── langsmith_tracer.py  # LangSmith tracing integration
├── evaluation/
│   └── scoring.py           # Agent output quality scoring
├── frontend/                # Next.js frontend dashboard
├── backend/                 # Additional backend services
├── docker-compose.yml       # PostgreSQL + Redis + API containers
├── Dockerfile               # Production container for API server
├── requirements.txt         # Python dependencies
└── README.md
```

---

## Quick Start

### Prerequisites
- [Docker](https://docs.docker.com/get-docker/) and Docker Compose installed
- [Ollama](https://ollama.com) installed and running locally with `llama3` pulled

```bash
# Install Ollama (Linux)
curl -fsSL https://ollama.com/install.sh | sh

# Pull the LLM model
ollama pull llama3
```

### 1. Start Infrastructure Services

Start PostgreSQL and Redis using Docker Compose:

```bash
docker-compose up -d redis postgres
```

### 2. Install Python Dependencies

```bash
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

### 3. Configure Environment

Copy the example environment file and adjust as needed:

```bash
cp .env.example .env
```

Key variables in `.env`:

```env
# Redis
REDIS_URL=redis://localhost:6379

# PostgreSQL
POSTGRES_USER=user
POSTGRES_PASSWORD=password
POSTGRES_DB=agents
POSTGRES_HOST=localhost
POSTGRES_PORT=5432

# Ollama (local LLM)
OLLAMA_BASE_URL=http://localhost:11434

# LangSmith Observability (optional)
LANGCHAIN_TRACING_V2=true
LANGCHAIN_API_KEY=your_langsmith_key_here
```

### 4. Run the API Server

```bash
PYTHONPATH=. venv/bin/python -m uvicorn api.main:app --host 0.0.0.0 --port 8000 --reload
```

---

## API Endpoints

All endpoints except `/health` require the `X-API-Key` header.

| Method | Path | Auth | Description |
|--------|------|------|-------------|
| `GET`  | `/health` | ❌ | Service health + Redis status |
| `POST` | `/chat` | ✅ | Full LangGraph multi-agent DAG |
| `POST` | `/run` | ✅ | Same as `/chat` with detailed meta |
| `POST` | `/stream` | ✅ | Streaming (placeholder — next upgrade) |

### Example Requests

**Health Check:**
```bash
curl http://localhost:8000/health
# {"status": "ok", "redis": true}
```

**Chat — General Query (skips Tool node):**
```bash
curl -X POST http://localhost:8000/chat \
  -H "Content-Type: application/json" \
  -H "X-API-Key: dev-key-123" \
  -d '{"message": "Compare SQL vs NoSQL", "session_id": "demo"}'
```

**Chat — Math Query (routes through Tool node):**
```bash
curl -X POST http://localhost:8000/chat \
  -H "Content-Type: application/json" \
  -H "X-API-Key: dev-key-123" \
  -d '{"message": "Calculate the sum of 345 + 678", "session_id": "math_test"}'
```

**Default API Keys** (set in `api/auth.py`):
| Key | Role |
|-----|------|
| `dev-key-123` | Developer |
| `admin-key-456` | Admin |

---

## Docker Deployment (Full Stack)

To run the entire stack (API + Redis + PostgreSQL) in containers:

```bash
docker-compose up --build
```

Services exposed:
- **API**: `http://localhost:8000`
- **Redis**: `localhost:6379`
- **PostgreSQL**: `localhost:5432`

---

## Key Features

| Feature | Status | Description |
|---------|--------|-------------|
| LangGraph DAG | ✅ Active | Type-safe structured state machine |
| Conditional Routing | ✅ Active | Tool node bypassed for non-math queries |
| Redis Session Memory | ✅ Active | Async `get`/`set`/`lpush`/`lrange` ops |
| Rate Limiting Middleware | ✅ Active | 60 requests/min per IP via Redis |
| Request Logging Middleware | ✅ Active | `X-Process-Time` header on all responses |
| API Key Authentication | ✅ Active | `X-API-Key` header validation |
| Local Ollama LLM | ✅ Active | 100% offline, zero API cost |
| Local FAISS RAG | ✅ Active | Ollama-powered local embeddings |
| LangSmith Observability | 🔧 Optional | Enable via `LANGCHAIN_TRACING_V2=true` |
| PostgreSQL Persistence | 🚧 Planned | Schema migrations pending |
| Streaming SSE | 🚧 Planned | Endpoint placeholder ready at `/stream` |

---

## Extending the System

### Add a New Agent

1. Create `agents/my_agent.py` inheriting from `BaseAgent`
2. Implement the `run(self, input: str)` method, returning `{"output": {...}}`
3. Register in `agents/__init__.py`
4. Add a new node in `orchestrator/langgraph_graph.py` and wire edges

### Add a New Tool

1. Create `tools/my_tool.py` with `name`, `description`, `execute()`
2. Register in `tools/__init__.py`
3. Update `ToolAgent.run()` to invoke it conditionally

### Enable LangSmith Tracing

Set in `.env`:
```env
LANGCHAIN_TRACING_V2=true
LANGCHAIN_API_KEY=your_key_here
```

The tracer in `observability/langsmith_tracer.py` will automatically capture LangGraph node invocations.
