"""Compatibility API for the shared multi-agent graph and local RAG store."""

from __future__ import annotations

import asyncio
import json
import logging
import uuid
from contextlib import asynccontextmanager
from typing import Any

from fastapi import Depends, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, ConfigDict, Field

from api.auth import auth_configured, verify_api_key
from api.middleware import RateLimitMiddleware
from config.ollama_config import OllamaClient, close_shared_http_client
from config.settings import get_settings
from memory.memory_manager import MemoryManager
from orchestrator.langgraph_coordinator import build_langgraph
from orchestrator.runtime import (
    format_conversation_history,
    make_initial_state,
    public_run_result,
    stream_graph_updates,
)
from vectorstore.local_rag import LocalFAISSStore, LocalRAGPipeline

logger = logging.getLogger(__name__)

_graph = None
_rag: LocalRAGPipeline | None = None
_memory: MemoryManager | None = None
_run_semaphore: asyncio.Semaphore | None = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    global _graph, _rag, _memory, _run_semaphore

    try:
        model_status = await asyncio.wait_for(OllamaClient().readiness(), timeout=4.0)
        logger.info("Ollama reachable; %d models available", len(model_status["models"]))
    except Exception:
        logger.warning("Ollama is not reachable during startup")

    _graph = build_langgraph()
    _rag = LocalRAGPipeline(
        LocalFAISSStore(index_path=get_settings().compat_faiss_index_path)
    )
    _rag.load()
    _memory = MemoryManager()
    app.state.rate_limit_redis = _memory.redis.client
    _run_semaphore = asyncio.Semaphore(get_settings().max_concurrent_runs)
    try:
        yield
    finally:
        try:
            if _memory is not None:
                await _memory.close()
        finally:
            await close_shared_http_client()
            _graph = None
            _rag = None
            _memory = None
            _run_semaphore = None
            logger.info("LangGraph API shut down")


app = FastAPI(
    title="Multi-Agent AI System (Ollama)",
    version="4.0.0",
    description=(
        "Compatibility routes for the shared Ollama/LangGraph workflow. "
        "Health is public; run, stream, ingest, and search require X-API-Key. "
        "See API_ENDPOINTS.md for request limits and SSE behavior."
    ),
    lifespan=lifespan,
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=get_settings().cors_origins,
    allow_credentials=False,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["Content-Type", "X-API-Key"],
)
app.add_middleware(RateLimitMiddleware, requests_per_minute=get_settings().rate_limit_rpm)


class RunRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    query: str = Field(..., min_length=1, max_length=10_000)
    session_id: str | None = Field(
        default=None,
        min_length=1,
        max_length=128,
        pattern=r"^[A-Za-z0-9_.:-]+$",
    )


class RunResponse(BaseModel):
    session_id: str
    final_output: str | None = None
    reflection_rounds: int = 0
    reflection_score: dict[str, Any] | None = None
    critic_verdict: str | None = None
    plan: list[dict[str, Any]] | None = None


class IngestRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    text: str = Field(..., min_length=1, max_length=100_000)
    metadata: dict[str, Any] | None = None


class SearchRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    query: str = Field(..., min_length=1, max_length=2_000)
    k: int = Field(default=5, ge=1, le=20)


async def _execute(req: RunRequest, principal: str) -> tuple[str, dict[str, Any]]:
    if _graph is None or _run_semaphore is None:
        raise HTTPException(status_code=503, detail="System is not ready")

    session_id = req.session_id or str(uuid.uuid4())
    memory_session = f"{principal}:{session_id}"
    rag_context = ""
    if _rag is not None:
        try:
            rag_context = await _rag.retrieve_and_format(req.query)
        except Exception:
            logger.exception("RAG retrieval failed")

    try:
        await asyncio.wait_for(_run_semaphore.acquire(), timeout=0.1)
    except asyncio.TimeoutError as exc:
        raise HTTPException(status_code=503, detail="Agent capacity is full") from exc

    try:
        history = await _memory.get_history(memory_session) if _memory else []
        state = await asyncio.wait_for(
            _graph.ainvoke(
                make_initial_state(
                    req.query,
                    session_id,
                    rag_context,
                    format_conversation_history(history),
                )
            ),
            timeout=get_settings().agent_timeout_seconds,
        )
        if _memory:
            await _memory.add_message(memory_session, {"role": "user", "content": req.query})
            await _memory.add_message(
                memory_session,
                {"role": "assistant", "content": state.get("final_output", "")},
            )
    except asyncio.TimeoutError as exc:
        raise HTTPException(status_code=504, detail="Agent run timed out") from exc
    except Exception as exc:
        logger.exception("Agent run failed")
        raise HTTPException(status_code=500, detail="Agent run failed") from exc
    finally:
        _run_semaphore.release()

    return session_id, public_run_result(state)


@app.post("/langgraph/run", response_model=RunResponse, summary="Run the LangGraph workflow", tags=["agents"])
async def run(req: RunRequest, user=Depends(verify_api_key)):
    session_id, result = await _execute(req, user)
    return RunResponse(session_id=session_id, **result)


@app.post("/langgraph/stream", summary="Stream workflow progress using SSE", tags=["agents"])
async def stream(req: RunRequest, user=Depends(verify_api_key)):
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

            session_id = req.session_id or str(uuid.uuid4())
            session_key = f"{user}:{session_id}"
            rag_ctx = ""
            if _rag is not None:
                try:
                    rag_ctx = await _rag.retrieve_and_format(req.query)
                except Exception:
                    logger.exception("RAG retrieval failed during streamed run")
            history = await _memory.get_history(session_key) if _memory else []
            state = make_initial_state(
                req.query, session_id, rag_ctx, format_conversation_history(history)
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
                await _memory.add_message(session_key, {"role": "user", "content": req.query})
                await _memory.add_message(session_key, {
                    "role": "assistant", "content": final_state.get("final_output", "")
                })
            payload = {"node": "complete", "session_id": session_id}
            payload.update(public_run_result(final_state))
            yield f"data: {json.dumps(payload)}\n\n"
            yield "data: [DONE]\n\n"
        except HTTPException as exc:
            yield f"data: {json.dumps({'error': exc.detail, 'status': exc.status_code})}\n\n"
        except asyncio.TimeoutError:
            yield f"data: {json.dumps({'error': 'Agent run timed out', 'status': 504})}\n\n"
        except Exception:
            logger.exception("Streaming agent run failed")
            yield f"data: {json.dumps({'error': 'Agent run failed', 'status': 500})}\n\n"
        finally:
            if acquired and _run_semaphore is not None:
                _run_semaphore.release()

    return StreamingResponse(
        events(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@app.post("/langgraph/ingest", summary="Add text to the compatibility retrieval store", tags=["retrieval"])
async def ingest(req: IngestRequest, user=Depends(verify_api_key)):
    if _rag is None:
        raise HTTPException(status_code=503, detail="RAG is not ready")
    try:
        count = await _rag.ingest_text(req.text, req.metadata)
    except Exception as exc:
        logger.exception("Document ingestion failed")
        raise HTTPException(status_code=503, detail="Document ingestion failed") from exc
    return {"message": f"Ingested {count} chunks", "chunks_added": count}


@app.post("/langgraph/search", summary="Search the compatibility retrieval store", tags=["retrieval"])
async def search(req: SearchRequest, user=Depends(verify_api_key)):
    if _rag is None:
        raise HTTPException(status_code=503, detail="RAG is not ready")
    try:
        results = await _rag.search(req.query, k=req.k)
    except Exception as exc:
        logger.exception("Document search failed")
        raise HTTPException(status_code=503, detail="Document search failed") from exc
    return {"query": req.query, "results": results}


@app.get("/langgraph/health", summary="Check compatibility API readiness", tags=["health"])
async def health():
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
    try:
        redis_status = await asyncio.wait_for(
            _memory.health(), timeout=2.5
        ) if _memory else False
    except Exception:
        redis_status = False
    auth_status = auth_configured()
    ready = (
        auth_status
        and redis_status
        and ollama_status["server"]
        and ollama_status["llm_model"]
        and ollama_status["embedding_model"]
    )
    return {
        "status": "ok" if ready else "degraded",
        "auth_configured": auth_status,
        "redis": redis_status,
        "ollama": ollama_status["server"],
        "llm_model": ollama_status["llm_model"],
        "embedding_model": ollama_status["embedding_model"],
        "models": ollama_status["models"],
        "vector_store_docs": _rag.doc_count if _rag else 0,
    }
