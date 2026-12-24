# Multi-Agent AI Platform (LangGraph-Powered)

An on-device multi-agent service that runs specialist Ollama agents through one shared LangGraph workflow, with bounded Redis conversation memory, shared rate limits, and persistent local FAISS retrieval.

For setup steps on each operating system, see [How to use.md](How%20to%20use.md). For current routes, request schemas, authentication, and streaming behavior, see [API_ENDPOINTS.md](API_ENDPOINTS.md). The legacy `How_To_Run*.txt` files are kept as brief pointers to these current guides.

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
Redis Cache                 LangGraph Engine
(sessions/limits)           (shared agents DAG)
                                   │
                                   ▼
                  ┌─────────────── DAG ──────────────────┐
                  │                                       │
                  │ Planner → Research → Reasoning         │
                  │                         │              │
                  │ arithmetic? → Calculator (optional)    │
                  │                         ▼              │
                  │ Writer → Reflection → revise if needed │
                  │                ▼                       │
                  │       Critic → one bounded fix pass    │
                  └──────────────── Final Output ──────────┘
```

### Core Stack

| Component | Technology | Description |
|-----------|------------|-------------|
| **Frontend** | Next.js | Local web dashboard |
| **API Gateway** | FastAPI | Auth, routing & middleware |
| **Orchestration** | LangGraph | Stateful DAG execution engine |
| **LLM Backend** | Ollama (Local) | Local model inference; model downloads require internet |
| **Rate Limiting** | Redis Middleware | 60 req/min per client IP by default |
| **Conversation Memory** | Redis | Bounded per-API-key session history |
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
│   ├── redis_memory.py      # Redis async client and bounded list storage
│   └── memory_manager.py    # Session storage & history manager
├── vectorstore/
│   ├── local_rag.py         # FAISS vector store + Ollama embeddings
├── orchestrator/
│   ├── langgraph_graph.py   # Legacy graph; primary runtime uses coordinator below
│   ├── langgraph_coordinator.py  # Ollama-backed full coordinator
│   └── agent_coordinator.py # Legacy coordinator (reference only)
├── api/
│   ├── main.py              # FastAPI app: lifespan, middleware, endpoints
│   ├── auth.py              # X-API-Key header validator
│   ├── middleware.py        # RateLimitMiddleware + RequestLoggingMiddleware
│   └── langgraph_api.py     # Compatibility API using the shared graph |
├── config/
│   └── settings.py          # Pydantic settings — env vars & defaults
├── observability/
│   └── langsmith_tracer.py  # LangSmith tracing integration
├── evaluation/
│   └── scoring.py           # Agent output quality scoring
├── frontend/                # Next.js dashboard
├── scripts/                 # Shared frontend supervisor and build helper
├── compose.yaml             # API + Redis; frontend runs as a local Node service
├── compose.linux.yaml       # Linux host-gateway mapping for Ollama
├── Dockerfile               # Existing direct-build image
├── Dockerfile.api           # Lean API image used by compose.yaml
├── Windows/                 # PowerShell scripts and .bat launchers
├── macOS/                   # Shell scripts and double-click .command launchers
├── Linux/                   # Executable shell scripts
├── requirements.txt         # Python dependencies
└── README.md
```

---

## Quick Start

### Platform Launchers

Each platform folder contains **Install Dependencies**, **Run**, and **Stop** launchers. The installer creates `.env` with a random API key if needed, runs `npm ci`, builds the production frontend, and builds the API image. Run starts the frontend plus API and Redis; Stop shuts them down while keeping Redis and FAISS data volumes.

- **Windows:** double-click the matching `.bat` file in `Windows/` (Docker Desktop must be running).
- **macOS:** double-click the matching `.command` file in `macOS/`, or run its `.sh` counterpart in Terminal.
- **Linux:** run the executable scripts in `Linux/` from any working directory.

The launchers need Docker Engine/Desktop with Compose v2, Node.js 20.9 or newer, and npm. Ollama runs on the host; install both configured models before using chat. On Linux, Ollama must listen on an address reachable from the Docker bridge. The launcher reports degraded API health when Ollama or either model is unavailable. API routes still require the locally generated/configured `X-API-Key`; this is separate from Ollama model credentials.

### Prerequisites
- [Docker](https://docs.docker.com/get-docker/) and Docker Compose installed
- [Ollama](https://ollama.com) installed and running locally with `llama3` and `nomic-embed-text` pulled
- Node.js 20.9+ and npm for the frontend
- Python 3.12 for running the API outside Docker

```bash
# Install Ollama (Linux)
curl -fsSL https://ollama.com/install.sh | sh

# Pull the LLM model
ollama pull llama3
ollama pull nomic-embed-text
```

### Manual API Setup (Optional)

Use the platform launchers for normal use. For direct API development, create `.env`, set a long random `API_KEYS` value, and set `REDIS_URL=redis://localhost:6379/0`. Start Redis with Compose, then install Python 3.12 dependencies:

```bash
cp .env.example .env
# Edit .env and set API_KEYS to a long random value.
docker compose up -d redis
python3.12 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

Run the API with:

```bash
PYTHONPATH=. venv/bin/python -m uvicorn api.main:app --host 0.0.0.0 --port 8000 --reload
```

---

## API Endpoints

The primary API endpoint reference, request schemas, auth behavior, streaming format, and frontend proxy details are documented in [API_ENDPOINTS.md](API_ENDPOINTS.md). The primary API runs on port `8000`; the compatibility API on port `8001` is optional and is not started by the standard launchers.

| Method | Path | Auth | Description |
|--------|------|------|-------------|
| `GET`  | `/health` | ❌ | Readiness for Redis, API-key configuration, Ollama, and both configured models |
| `POST` | `/chat` | ✅ | Full LangGraph multi-agent DAG |
| `POST` | `/run` | ✅ | Compatibility alias; returns response and plan |
| `POST` | `/ingest` | ✅ | Add text to persistent local retrieval |
| `POST` | `/search` | ✅ | Search the local retrieval store |
| `POST` | `/stream` | ✅ | Server-sent graph node updates and final result |

### Example Requests

**Health Check:**
```bash
curl http://localhost:8000/health
# Ready only when Redis, API keys, Ollama, and both configured models are available.
```

**Chat — General Query:**
```bash
curl -X POST http://localhost:8000/chat \
  -H "Content-Type: application/json" \
  -H "X-API-Key: $API_KEY" \
  -d '{"message": "Compare SQL vs NoSQL", "session_id": "demo"}'
```

**Chat — Arithmetic Query (the workflow may use the calculator):**
```bash
curl -X POST http://localhost:8000/chat \
  -H "Content-Type: application/json" \
  -H "X-API-Key: $API_KEY" \
  -d '{"message": "Calculate the sum of 345 + 678", "session_id": "math_test"}'
```

For shell examples, set `API_KEY` to one of the values configured in `.env`. There are no source-code default credentials. The `/health` endpoint remains public; chat, run, stream, ingest, and search routes require authentication.

The compatibility API on port `8001` uses the same shared graph and keeps its own FAISS index to avoid concurrent file writes with the primary API. The dashboard uses a server-side Next.js proxy, so the key stays out of browser code. Arbitrary Python execution remains disabled; arithmetic expressions use a bounded AST calculator. For setup and platform-specific steps, see [How to use.md](How%20to%20use.md).

---

## Docker Services

To run only the API and Redis in containers, first create `.env` with `API_KEYS` (the launcher can do this for you), then run `docker compose up --build`. The frontend is started separately by the platform Run launcher. On Linux, use the launcher so it includes the host-gateway mapping. Configure host Ollama reachability with a restrictive firewall.

```bash
docker compose up --build
```

Services exposed by Compose and the platform launcher:
- **API**: `http://localhost:8000`
- **Frontend**: `http://localhost:3000` (started by the platform launcher)

---

## Key Features

| Feature | Status | Description |
|---------|--------|-------------|
| LangGraph DAG | ✅ Active | Type-safe structured state machine |
| Conditional Routing | ✅ Active | Deterministic calculator node for arithmetic requests |
| Redis Session Memory | ✅ Active | Bounded per-key conversation history with TTL |
| Rate Limiting Middleware | ✅ Active | Shared Redis limits with bounded local fallback |
| Request Logging Middleware | ✅ Active | `X-Process-Time` header on all responses |
| API Key Authentication | ✅ Active | `X-API-Key` header validation |
| Local Ollama LLM | ✅ Active | 100% offline, zero API cost |
| Local FAISS RAG | ✅ Active | Ollama-powered local embeddings |
| LangSmith Observability | 🔧 Optional | Enable with the `LANGSMITH_*` settings |
| Arbitrary Python Tool | ⛔ Disabled | Requires an OS-level sandbox |

---

## Extending the System

### Add a New Agent

1. Create `agents/my_agent.py` inheriting from `BaseAgent`
2. Implement the `run(self, input: str)` method, returning `{"output": {...}}`
3. Register in `agents/__init__.py`
4. Add a node in `orchestrator/langgraph_coordinator.py` and wire its edges

### Add a New Tool

1. Create `tools/my_tool.py` with `name`, `description`, `execute()`
2. Register in `tools/__init__.py`
3. Update `ToolAgent.run()` to invoke it conditionally

### Enable LangSmith Tracing

Set in `.env`:
```env
LANGSMITH_TRACING=true
LANGSMITH_API_KEY=your_key_here
```

The tracer in `observability/langsmith_tracer.py` will automatically capture LangGraph node invocations.
