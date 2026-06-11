# Multi-Agent AI System

A modular, production-ready multi-agent system that orchestrates specialist AI agents (Planner, Research, Reasoning, Tool, Writer) to decompose and execute complex tasks.

## Architecture

```
User Request (API)
       │
       ▼
┌──────────────┐
│  FastAPI      │  POST /run, POST /chat
│  (api/main)   │
└──────┬───────┘
       │
       ▼
┌──────────────┐
│ Coordinator   │  orchestrator/agent_coordinator.py
│ (Orchestrator)│
└──────┬───────┘
       │
       ▼
┌──────────────┐
│ Planner Agent │  Decomposes goal → sub-task plan (JSON)
└──────┬───────┘
       │  plan
       ▼
┌──────────────────────────────────────────────┐
│          Parallel / Sequential Execution      │
│                                               │
│  ┌─────────┐  ┌─────────┐  ┌─────────┐      │
│  │Research │  │Reasoning│  │  Tool   │      │
│  │ Agent   │  │ Agent   │  │ Agent   │      │
│  └────┬────┘  └────┬────┘  └────┬────┘      │
│       │            │            │             │
│       ▼            ▼            ▼             │
│  ┌──────────────────────────────────┐        │
│  │         Shared Context           │        │
│  └──────────────┬───────────────────┘        │
└─────────────────┼────────────────────────────┘
                  │
                  ▼
           ┌──────────────┐
           │ Writer Agent │  Produces final polished output
           └──────┬───────┘
                  │
                  ▼
           Final Response
```

### Supporting Infrastructure

| Component | Module | Technology |
|-----------|--------|------------|
| Short-term memory | `memory/redis_memory.py` | Redis (async) |
| Vector store (RAG) | `vectorstore/faiss_store.py` | FAISS + OpenAI Embeddings |
| Web search | `tools/search_tool.py` | SerpAPI / Tavily (plug-in) |
| Calculator | `tools/calculator_tool.py` | AST-based safe eval |
| Configuration | `config/settings.py` | pydantic-settings |

## Project Structure

```
multi_agent_ai_system/
├── agents/
│   ├── base.py              # Abstract base agent (LLM calls, ReAct loop)
│   ├── planner_agent.py     # Goal → sub-task plan
│   ├── research_agent.py    # Information retrieval
│   ├── reasoning_agent.py   # Chain-of-thought analysis
│   ├── tool_agent.py        # Structured tool execution
│   └── writer_agent.py      # Final output generation
├── tools/
│   ├── __init__.py          # Tool registry
│   ├── search_tool.py       # Web search wrapper
│   └── calculator_tool.py   # Safe math evaluator
├── memory/
│   └── redis_memory.py      # Redis conversation memory
├── vectorstore/
│   └── faiss_store.py       # FAISS vector store for RAG
├── orchestrator/
│   └── agent_coordinator.py # Pipeline orchestrator
├── api/
│   └── main.py              # FastAPI REST endpoints
├── config/
│   └── settings.py          # Central configuration
├── requirements.txt
└── README.md
```

## Quick Start

### 1. Clone and install

```bash
cd Multi-Agent_AI_System
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

### 2. Configure environment

```bash
cp .env.example .env
# Edit .env with your API keys
```

Required variables:
```env
LLM_PROVIDER=openai
OPENAI_API_KEY=sk-...
REDIS_URL=redis://localhost:6379/0
```

### 3. Start Redis (if using memory)

```bash
docker run -d -p 6379:6379 redis:7-alpine
```

### 4. Run the API

```bash
uvicorn api.main:app --reload --host 0.0.0.0 --port 8000
```

### 5. Test

```bash
curl -X POST http://localhost:8000/run \
  -H "Content-Type: application/json" \
  -d '{"goal": "Compare the pros and cons of microservices vs monolithic architecture", "mode": "full"}'
```

## API Endpoints

| Method | Path | Description |
|--------|------|-------------|
| POST | `/run` | Full multi-agent pipeline |
| POST | `/chat` | Single-turn chat (writer only) |
| GET | `/health` | Health check |
| GET | `/sessions/{id}/history` | Conversation history |
| DELETE | `/sessions/{id}` | Clear session memory |

## Pipeline Modes

| Mode | Description |
|------|-------------|
| `full` | Planner → Research/Reasoning/Tool → Writer |
| `research` | Research → Writer (skip reasoning/tools) |
| `direct` | Writer only (no planning) |

## Best Practices Implemented

- **Provider-agnostic LLM layer** — swap OpenAI, Anthropic, or Azure via config
- **ReAct loop** — agents can call tools in a reasoning loop
- **Dependency-ordered execution** — sub-tasks run in the right sequence
- **Async everywhere** — non-blocking I/O for production scalability
- **Safe tool execution** — calculator uses AST parsing, no `eval()`
- **Session-scoped memory** — Redis TTL ensures automatic cleanup
- **Timeout guards** — pipeline cannot run indefinitely
- **Structured logging** — ready for production observability

## Extending the System

### Add a new agent

1. Create `agents/my_agent.py` inheriting from `BaseAgent`
2. Implement `system_prompt` and `run`
3. Register in `agents/__init__.py`
4. Add to `AGENT_REGISTRY` in `orchestrator/agent_coordinator.py`

### Add a new tool

1. Create `tools/my_tool.py` with `name`, `description`, `schema`, `execute`
2. Register in `tools/__init__.py`
3. Tools are automatically available to all agents via the ReAct loop

### Switch LLM provider

```env
LLM_PROVIDER=anthropic
ANTHROPIC_API_KEY=sk-ant-...
ANTHROPIC_MODEL=claude-sonnet-4-20250514
```
