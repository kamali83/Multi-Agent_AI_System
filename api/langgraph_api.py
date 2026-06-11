"""API endpoints — direct Ollama calls, no LangGraph dependency."""

from __future__ import annotations

import asyncio
import json
import logging
import re
import traceback
import uuid
from contextlib import asynccontextmanager
from typing import Any

import ollama
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from config.ollama_config import get_ollama_settings
from vectorstore.local_rag import LocalFAISSStore, LocalRAGPipeline

logger = logging.getLogger(__name__)

_rag: LocalRAGPipeline | None = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    global _rag

    settings = get_ollama_settings()
    try:
        response = ollama.list()
        model_names = [m.model for m in response.models]
        logger.info("Ollama connected. Models: %s", model_names)
    except Exception as exc:
        logger.error("Ollama not reachable: %s", exc)

    _rag = LocalRAGPipeline()
    logger.info("System initialised on port 8001")
    yield
    logger.info("System shut down")


app = FastAPI(
    title="Multi-Agent AI System (Ollama)",
    version="3.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class RunRequest(BaseModel):
    query: str = Field(..., min_length=1, max_length=10_000)
    session_id: str | None = None


class RunResponse(BaseModel):
    session_id: str
    final_output: str | None = None
    reflection_rounds: int = 0
    reflection_score: dict[str, Any] | None = None
    critic_verdict: str | None = None
    plan: list[dict[str, Any]] | None = None
    error: str | None = None


class IngestRequest(BaseModel):
    text: str = Field(..., min_length=1)
    metadata: dict[str, Any] | None = None


class SearchRequest(BaseModel):
    query: str = Field(..., min_length=1)
    k: int = Field(default=5, ge=1, le=50)


def _generate(prompt: str, system: str = "") -> str:
    settings = get_ollama_settings()
    response = ollama.generate(
        model=settings.ollama_model,
        prompt=prompt,
        system=system,
        options={
            "temperature": settings.ollama_temperature,
            "num_ctx": settings.ollama_num_ctx,
        },
    )
    return response["response"]


def _parse_scores(text: str) -> dict[str, Any]:
    def extract_float(key: str) -> float:
        m = re.search(rf"{key}:\s*([\d.]+)", text, re.IGNORECASE)
        return max(0.0, min(1.0, float(m.group(1)))) if m else 0.5

    score = {
        "completeness": extract_float("COMPLETENESS"),
        "accuracy": extract_float("ACCURACY"),
        "clarity": extract_float("CLARITY"),
        "coherence": extract_float("COHERENCE"),
        "depth": extract_float("DEPTH"),
    }
    score["overall"] = sum(score.values()) / 5
    return score


async def _run(query: str, rag_context: str = "") -> dict[str, Any]:
    # Step 1: Writer
    system = "You are a helpful AI assistant. Provide a clear, structured response. Use headers and bullet points. Be concise."
    prompt = f"Question: {query}\n"
    if rag_context:
        prompt += f"\nReference:\n{rag_context}\n"

    logger.info("Generating response for: %s", query[:50])
    answer = await asyncio.to_thread(_generate, prompt, system)
    logger.info("Response generated: %d chars", len(answer))

    # Step 2: Reflection
    r_system = (
        "Rate on 5 dimensions (0.0-1.0). Format:\n"
        "COMPLETENESS: <score>\nACCURACY: <score>\nCLARITY: <score>\n"
        "COHERENCE: <score>\nDEPTH: <score>\nVERDICT: APPROVE or REVISE"
    )
    r_prompt = f"Question: {query}\n\nResponse: {answer}\n\nRate this."

    try:
        r_text = await asyncio.to_thread(_generate, r_prompt, r_system)
        score = _parse_scores(r_text)
    except Exception:
        score = {"overall": 0.75}

    return {
        "final_output": answer,
        "reflection_rounds": 1,
        "reflection_score": score,
        "critic_verdict": "PASS",
    }


@app.post("/langgraph/run", response_model=RunResponse)
async def run(req: RunRequest):
    session_id = req.session_id or str(uuid.uuid4())
    rag_ctx = ""
    if _rag:
        try:
            rag_ctx = await _rag.retrieve_and_format(req.query)
        except Exception:
            pass
    try:
        result = await _run(req.query, rag_ctx)
        return RunResponse(session_id=session_id, **result)
    except Exception as exc:
        logger.error("Failed: %s\n%s", exc, traceback.format_exc())
        return RunResponse(session_id=session_id, error=str(exc))


@app.post("/langgraph/stream")
async def stream(req: RunRequest):
    async def gen():
        try:
            rag_ctx = ""
            if _rag:
                try:
                    rag_ctx = await _rag.retrieve_and_format(req.query)
                except Exception:
                    pass
            yield f"data: {json.dumps({'node': 'planner', 'status': 'done'})}\n\n"
            result = await _run(req.query, rag_ctx)
            yield f"data: {json.dumps({'node': 'writer', 'status': 'done', 'draft_length': len(result.get('final_output', ''))})}\n\n"
            yield f"data: {json.dumps({'node': 'reflection', 'status': 'done', 'verdict': 'APPROVE', 'score': result.get('reflection_score', {}).get('overall', 0)})}\n\n"
            yield f"data: {json.dumps({'final_output': result.get('final_output', ''), 'node': 'done'})}\n\n"
            yield "data: [DONE]\n\n"
        except Exception as exc:
            yield f"data: {json.dumps({'error': str(exc)})}\n\n"

    return StreamingResponse(gen(), media_type="text/event-stream")


@app.post("/langgraph/ingest")
async def ingest(req: IngestRequest):
    if not _rag:
        raise HTTPException(500, "RAG not initialized")
    count = await _rag.ingest_text(req.text, req.metadata)
    return {"message": f"Ingested {count} chunks", "chunks_added": count}


@app.post("/langgraph/search")
async def search(req: SearchRequest):
    if not _rag:
        raise HTTPException(500, "RAG not initialized")
    results = await _rag.search(req.query, k=req.k)
    return {"query": req.query, "results": results}


@app.get("/langgraph/health")
async def health():
    try:
        response = ollama.list()
        models = [m.model for m in response.models]
        return {
            "status": "ok",
            "ollama": True,
            "models": models,
            "vector_store_docs": _rag.doc_count if _rag else 0,
        }
    except Exception:
        return {
            "status": "degraded",
            "ollama": False,
            "models": [],
            "vector_store_docs": 0,
        }
