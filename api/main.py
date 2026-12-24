# pyrefly: ignore [missing-import]
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field, ConfigDict
from contextlib import asynccontextmanager

from orchestrator.langgraph_coordinator import build_langgraph

from memory.memory_manager import MemoryManager
from api.auth import auth_configured, verify_api_key
from fastapi import Depends
from api.middleware import RateLimitMiddleware, RequestLoggingMiddleware
from config.settings import get_settings
from config.ollama_config import OllamaClient, close_shared_http_client
from orchestrator.runtime import (
    format_conversation_history,
    make_initial_state,
    public_run_result,
    stream_graph_updates,
)
from vectorstore.local_rag import LocalRAGPipeline
import logging
import asyncio
import json
from fastapi.responses import StreamingResponse



# =========================
# REQUEST MODELS
# =========================

class ChatRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    message: str = Field(min_length=1, max_length=10_000)
    session_id: str = Field(default="default", min_length=1, max_length=128, pattern=r"^[A-Za-z0-9_.:-]+$")


# =========================
# GLOBALS
# =========================

_graph = None
_memory = None
_rag: LocalRAGPipeline | None = None
_run_semaphore: asyncio.Semaphore | None = None
logger = logging.getLogger(__name__)


class IngestRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    text: str = Field(min_length=1, max_length=100_000)
    metadata: dict | None = None


class SearchRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    query: str = Field(min_length=1, max_length=2_000)
    k: int = Field(default=5, ge=1, le=20)


# =========================
# LIFESPAN
# =========================

@asynccontextmanager
async def lifespan(app: FastAPI):
    global _graph, _memory, _rag, _run_semaphore

    _memory = MemoryManager()
    app.state.rate_limit_redis = _memory.redis.client

    _graph = build_langgraph()
    _rag = LocalRAGPipeline()
    _rag.load()
    _run_semaphore = asyncio.Semaphore(get_settings().max_concurrent_runs)

    try:
        yield
    finally:
        try:
            if _memory:
                await _memory.close()
        finally:
            try:
                await close_shared_http_client()
            finally:
                _graph = None
                _memory = None
                _rag = None
                _run_semaphore = None


# =========================
# APP INIT
# =========================

app = FastAPI(
    title="Multi-Agent AI System",
    version="1.0.0",
    description=(
        "Local Ollama and LangGraph multi-agent API. Health is public; "
        "chat, run, stream, ingest, and search require X-API-Key. "
        "See API_ENDPOINTS.md for request limits and SSE behavior."
    ),
    lifespan=lifespan
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=get_settings().cors_origins,
    allow_credentials=False,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["Content-Type", "X-API-Key"],
)
app.add_middleware(RequestLoggingMiddleware)
app.add_middleware(RateLimitMiddleware, requests_per_minute=get_settings().rate_limit_rpm)



# =========================
# HEALTH CHECK
# =========================

@app.get("/health", summary="Check API and dependency readiness", tags=["health"])
async def health():
    async def redis_ready() -> bool:
        if _memory is None:
            return False
        try:
            return await asyncio.wait_for(_memory.health(), timeout=2.5)
        except Exception:
            return False

    try:
        ollama_status = await asyncio.wait_for(
            OllamaClient().readiness(), timeout=4.0
        )
    except Exception:
        ollama_status = {
            "server": False,
            "models": [],
            "llm_model": False,
            "embedding_model": False,
        }
    redis_status = await redis_ready()
    auth_status = auth_configured()
    ready = (
        redis_status
        and auth_status
        and ollama_status["server"]
        and ollama_status["llm_model"]
        and ollama_status["embedding_model"]
    )
    return {
        "status": "ok" if ready else "degraded",
        "redis": redis_status,
        "ollama": ollama_status["server"],
        "llm_model": ollama_status["llm_model"],
        "embedding_model": ollama_status["embedding_model"],
        "models": ollama_status["models"],
        "auth_configured": auth_status,
        "vector_store_docs": _rag.doc_count if _rag else 0,
    }


# =========================
# CHAT ENDPOINT
# =========================

async def _run_request(request: ChatRequest, principal: str) -> dict:

    if not _graph:
        raise HTTPException(status_code=503, detail="System is not ready")
    if _run_semaphore is None:
        raise HTTPException(status_code=503, detail="System is not ready")

    try:
        try:
            await asyncio.wait_for(_run_semaphore.acquire(), timeout=0.1)
        except asyncio.TimeoutError as e:
            raise HTTPException(status_code=503, detail="Agent capacity is full") from e
        try:
            rag_context = ""
            if _rag is not None:
                try:
                    rag_context = await _rag.retrieve_and_format(request.message)
                except Exception:
                    logger.exception("RAG retrieval failed")
            initial_state = make_initial_state(
                request.message,
                request.session_id,
                rag_context,
                format_conversation_history(
                    await _memory.get_history(f"{principal}:{request.session_id}")
                ) if _memory else "",
            )
            result = await asyncio.wait_for(
                _graph.ainvoke(initial_state),
                timeout=get_settings().agent_timeout_seconds,
            )
            if _memory:
                memory_session = f"{principal}:{request.session_id}"
                await _memory.add_message(memory_session, {"role": "user", "content": request.message})
                await _memory.add_message(memory_session, {"role": "assistant", "content": result.get("final_output", "")})
        finally:
            _run_semaphore.release()
        return result
    except asyncio.TimeoutError as e:
        raise HTTPException(status_code=504, detail="Agent run timed out") from e

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail="Agent run failed") from e


@app.post("/chat", summary="Run the multi-agent workflow", tags=["agents"])
async def chat(request: ChatRequest, user=Depends(verify_api_key)):
    result = await _run_request(request, user)
    return {"status": "success", "session_id": request.session_id,
            "response": result.get("final_output", ""), "plan": result.get("plan", []),
            "reflection_rounds": result.get("reflection_round", 0),
            "reflection_score": result.get("reflection_score", {}),
            "critic_verdict": result.get("critic_verdict", "")}


# =========================
# RUN PIPELINE (OPTIONAL)
# =========================

@app.post("/run", summary="Run the workflow using the compatibility response", tags=["agents"])
async def run_pipeline(request: ChatRequest, user=Depends(verify_api_key)):
    result = await _run_request(request, user)
    return {"status": "success", "session_id": request.session_id,
            "response": result.get("final_output", ""), "meta": {"plan": result.get("plan", [])}}


@app.post("/ingest", summary="Add text to local retrieval", tags=["retrieval"])
async def ingest(request: IngestRequest, user=Depends(verify_api_key)):
    if _rag is None:
        raise HTTPException(status_code=503, detail="RAG is not ready")
    try:
        count = await _rag.ingest_text(request.text, request.metadata)
    except Exception as exc:
        logger.exception("Document ingestion failed")
        raise HTTPException(status_code=503, detail="Document ingestion failed") from exc
    return {"message": f"Ingested {count} chunks", "chunks_added": count}


@app.post("/search", summary="Search local retrieval", tags=["retrieval"])
async def search(request: SearchRequest, user=Depends(verify_api_key)):
    if _rag is None:
        raise HTTPException(status_code=503, detail="RAG is not ready")
    try:
        results = await _rag.search(request.query, request.k)
    except Exception as exc:
        logger.exception("Document search failed")
        raise HTTPException(status_code=503, detail="Document search failed") from exc
    return {"query": request.query, "results": results}


# =========================
# STREAM ENDPOINT (PLACEHOLDER READY)
# =========================

@app.post("/stream", summary="Stream workflow progress using SSE", tags=["agents"])
async def stream(request: ChatRequest, user=Depends(verify_api_key)):
    async def events():
        acquired = False
        try:
            yield f"data: {json.dumps({'node': 'run', 'status': 'started'})}\n\n"
            if _graph is None or _run_semaphore is None:
                raise HTTPException(status_code=503, detail="System is not ready")
            try:
                await asyncio.wait_for(_run_semaphore.acquire(), timeout=0.1)
                acquired = True
            except asyncio.TimeoutError as exc:
                raise HTTPException(status_code=503, detail="Agent capacity is full") from exc

            rag_context = ""
            if _rag is not None:
                try:
                    rag_context = await _rag.retrieve_and_format(request.message)
                except Exception:
                    logger.exception("RAG retrieval failed during streamed run")
            session_key = f"{user}:{request.session_id}"
            history = await _memory.get_history(session_key) if _memory else []
            state = make_initial_state(
                request.message,
                request.session_id,
                rag_context,
                format_conversation_history(history),
            )
            final_state = {}
            async for update in stream_graph_updates(
                _graph, state, get_settings().agent_timeout_seconds
            ):
                for node_name, node_update in update.items():
                    if isinstance(node_update, dict):
                        final_state.update(node_update)
                    yield f"data: {json.dumps({'node': node_name, 'status': 'done'})}\n\n"

            if _memory:
                await _memory.add_message(session_key, {"role": "user", "content": request.message})
                await _memory.add_message(session_key, {
                    "role": "assistant", "content": final_state.get("final_output", "")
                })
            payload = {"node": "complete", "session_id": request.session_id}
            payload.update(public_run_result(final_state))
            yield f"data: {json.dumps(payload)}\n\n"
            yield "data: [DONE]\n\n"
        except HTTPException as exc:
            yield f"data: {json.dumps({'error': exc.detail, 'status': exc.status_code})}\n\n"
        except asyncio.TimeoutError:
            yield f"data: {json.dumps({'error': 'Agent run timed out', 'status': 504})}\n\n"
        except Exception:
            logger.exception("Streamed agent run failed")
            yield f"data: {json.dumps({'error': 'Agent run failed', 'status': 500})}\n\n"
        finally:
            if acquired and _run_semaphore is not None:
                _run_semaphore.release()

    return StreamingResponse(
        events(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
