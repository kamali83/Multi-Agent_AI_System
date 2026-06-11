"""FastAPI application — REST interface for the Multi-Agent AI System.

Endpoints
---------
POST   /run                   — run the full pipeline
POST   /chat                  — single-turn chat (writer agent only)
POST   /stream                — SSE streaming pipeline execution
POST   /documents/ingest      — ingest documents into vector store
POST   /documents/search      — search documents (RAG)
GET    /health                — liveness check
GET    /sessions/{id}/history — retrieve conversation history
DELETE /sessions/{id}         — clear session memory
"""

from __future__ import annotations

import asyncio
import json
import logging
from contextlib import asynccontextmanager
from typing import Any

from fastapi import Depends, FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from api.auth import verify_api_key
from api.middleware import RateLimitMiddleware, RequestLoggingMiddleware
from config.settings import get_settings
from orchestrator.agent_coordinator import AgentCoordinator

logger = logging.getLogger(__name__)

_coordinator: AgentCoordinator | None = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    global _coordinator
    _coordinator = AgentCoordinator()
    logger.info("Multi-Agent system initialised")
    yield
    if _coordinator:
        await _coordinator.shutdown()
    logger.info("Multi-Agent system shut down")


settings = get_settings()
app = FastAPI(
    title="Multi-Agent AI System",
    version="2.0.0",
    description="A modular multi-agent system with RAG, tools, and memory",
    lifespan=lifespan,
)

app.add_middleware(RequestLoggingMiddleware)
app.add_middleware(RateLimitMiddleware, requests_per_minute=settings.rate_limit_rpm)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ── request / response models ─────────────────────────────────────────────
class RunRequest(BaseModel):
    goal: str = Field(..., min_length=1, max_length=10_000)
    session_id: str | None = None
    mode: str = Field(default="full", pattern="^(full|direct|research)$")


class ChatRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=10_000)
    session_id: str | None = None


class RunResponse(BaseModel):
    session_id: str
    plan: list[dict[str, Any]] | None = None
    final_output: str | None = None
    error: str | None = None


class HealthResponse(BaseModel):
    status: str
    redis: bool


class IngestResponse(BaseModel):
    message: str
    chunks_added: int


class SearchRequest(BaseModel):
    query: str = Field(..., min_length=1, max_length=5_000)
    k: int = Field(default=5, ge=1, le=50)


# ── endpoints ──────────────────────────────────────────────────────────────
@app.post("/run", response_model=RunResponse)
async def run_pipeline(req: RunRequest, _api_key: str = Depends(verify_api_key)):
    assert _coordinator is not None
    result = await _coordinator.run(req.goal, session_id=req.session_id, mode=req.mode)
    return RunResponse(**result)


@app.post("/chat", response_model=RunResponse)
async def chat(req: ChatRequest, _api_key: str = Depends(verify_api_key)):
    assert _coordinator is not None
    result = await _coordinator.run(
        req.message, session_id=req.session_id, mode="direct"
    )
    return RunResponse(**result)


@app.post("/stream")
async def stream_pipeline(req: RunRequest, _api_key: str = Depends(verify_api_key)):
    """SSE streaming — yields agent outputs as they complete."""
    assert _coordinator is not None

    async def event_generator():
        try:
            async for event in _coordinator.run_streaming(
                req.goal, session_id=req.session_id, mode=req.mode
            ):
                yield f"data: {json.dumps(event)}\n\n"
            yield "data: [DONE]\n\n"
        except Exception as exc:
            yield f"data: {json.dumps({'error': str(exc)})}\n\n"

    return StreamingResponse(event_generator(), media_type="text/event-stream")


@app.post("/documents/ingest", response_model=IngestResponse)
async def ingest_document(
    file: UploadFile = File(...),
    metadata: str = Form(default="{}"),
    _api_key: str = Depends(verify_api_key),
):
    """Upload and ingest a document into the vector store."""
    assert _coordinator is not None
    if not file.filename:
        raise HTTPException(400, "No file provided")

    import os
    import tempfile

    suffix = os.path.splitext(file.filename)[1]
    with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
        content = await file.read()
        tmp.write(content)
        tmp_path = tmp.name

    try:
        meta = json.loads(metadata)
        meta["filename"] = file.filename
        chunks = await _coordinator.ingest_document(tmp_path, meta)
        return IngestResponse(message=f"Ingested {file.filename}", chunks_added=chunks)
    finally:
        os.unlink(tmp_path)


@app.post("/documents/search")
async def search_documents(req: SearchRequest, _api_key: str = Depends(verify_api_key)):
    """Search ingested documents (RAG)."""
    assert _coordinator is not None
    results = await _coordinator.search_documents(req.query, k=req.k)
    return {"query": req.query, "results": results}


@app.get("/health", response_model=HealthResponse)
async def health():
    assert _coordinator is not None
    redis_ok = await _coordinator.memory.health()
    return HealthResponse(status="ok", redis=redis_ok)


@app.get("/sessions/{session_id}/history")
async def get_history(session_id: str, agent: str = "coordinator", limit: int = 50):
    assert _coordinator is not None
    history = await _coordinator.memory.get_history(session_id, agent, limit=limit)
    return {"session_id": session_id, "agent": agent, "history": history}


@app.delete("/sessions/{session_id}")
async def clear_session(session_id: str):
    assert _coordinator is not None
    deleted = await _coordinator.memory.clear_session(session_id)
    return {"session_id": session_id, "keys_deleted": deleted}
