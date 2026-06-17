# pyrefly: ignore [missing-import]
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from contextlib import asynccontextmanager

from agents.planner_agent import PlannerAgent
from agents.research_agent import ResearchAgent
from agents.reasoning_agent import ReasoningAgent
from agents.tool_agent import ToolAgent
from agents.reflection_agent import ReflectionAgent
from agents.writer_agent import WriterAgent

from orchestrator.langgraph_graph import LangGraphCoordinator

from memory.memory_manager import MemoryManager
from api.auth import verify_api_key
from fastapi import Depends
from api.middleware import RateLimitMiddleware, RequestLoggingMiddleware



# =========================
# REQUEST MODELS
# =========================

class ChatRequest(BaseModel):
    message: str
    session_id: str = "default"


# =========================
# GLOBALS
# =========================

_coordinator = None
_memory = None


# =========================
# LIFESPAN
# =========================

@asynccontextmanager
async def lifespan(app: FastAPI):
    global _coordinator, _memory

    _memory = MemoryManager()

    _coordinator = LangGraphCoordinator(
        planner=PlannerAgent(),
        research=ResearchAgent(),
        reasoning=ReasoningAgent(),
        tool=ToolAgent(),
        reflection=ReflectionAgent(),
        writer=WriterAgent()
    )

    yield

    # cleanup (if needed)
    _coordinator = None
    _memory = None


# =========================
# APP INIT
# =========================

app = FastAPI(
    title="Multi-Agent AI System",
    version="1.0.0",
    lifespan=lifespan
)

app.add_middleware(RequestLoggingMiddleware)
app.add_middleware(RateLimitMiddleware, requests_per_minute=60)



# =========================
# HEALTH CHECK
# =========================

@app.get("/health")
async def health():
    try:
        redis_status = False

        if _memory:
            redis_status = await _memory.health()

        return {
            "status": "ok",
            "redis": redis_status
        }

    except Exception as e:
        return {
            "status": "degraded",
            "redis": False,
            "error": str(e)
        }


# =========================
# CHAT ENDPOINT
# =========================

@app.post("/chat")
async def chat(request: ChatRequest, user=Depends(verify_api_key)):

    if not _coordinator:
        raise HTTPException(status_code=500, detail="System not initialized")

    try:
        result = await _coordinator.run(request.message)

        return {
            "status": "success",
            "session_id": request.session_id,
            "response": result["response"],
            "plan": result["plan"]
        }

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# =========================
# RUN PIPELINE (OPTIONAL)
# =========================

@app.post("/run")
async def run_pipeline(request: ChatRequest, user=Depends(verify_api_key)):

    if not _coordinator:
        raise HTTPException(status_code=500, detail="System not initialized")

    try:
        result = await _coordinator.run(request.message)

        return {
            "status": "success",
            "session_id": request.session_id,
            "response": result["response"],
            "meta": {
                "plan": result["plan"]
            }
        }

    except Exception as e:
        return {
            "status": "error",
            "response": "Error during execution",
            "error": str(e)
        }


# =========================
# STREAM ENDPOINT (PLACEHOLDER READY)
# =========================

@app.post("/stream")
async def stream(request: ChatRequest):
    """
    Future upgrade: streaming tokens from LangGraph nodes
    """
    return {
        "status": "not_implemented",
        "message": "Streaming will be enabled in next upgrade"
    }
