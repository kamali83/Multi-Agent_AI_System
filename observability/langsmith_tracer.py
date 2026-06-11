"""LangSmith tracing integration for the Multi-Agent AI System.

Provides:
- Automatic tracing of all LLM calls
- Custom spans for agent execution
- Metadata tagging (agent name, session, pipeline mode)
- Evaluation hooks
- Cost tracking
"""

from __future__ import annotations

import logging
import time
from contextlib import asynccontextmanager
from typing import Any

from config.settings import get_settings

logger = logging.getLogger(__name__)


class LangSmithTracer:
    """Wraps LangSmith tracing for the multi-agent system."""

    def __init__(self) -> None:
        self.settings = get_settings()
        self._client: Any = None
        self._enabled = self.settings.langsmith_tracing and bool(
            self.settings.langsmith_api_key
        )

    def _get_client(self) -> Any:
        if self._client is None and self._enabled:
            try:
                from langsmith import Client

                self._client = Client(
                    api_key=self.settings.langsmith_api_key,
                    api_url="https://api.smith.langchain.com",
                )
                logger.info(
                    "LangSmith tracing enabled (project: %s)",
                    self.settings.langsmith_project,
                )
            except ImportError:
                logger.warning("langsmith package not installed — tracing disabled")
                self._enabled = False
        return self._client

    @property
    def is_enabled(self) -> bool:
        return self._enabled

    @asynccontextmanager
    async def trace_agent_run(
        self,
        agent_name: str,
        task: str,
        session_id: str | None = None,
        metadata: dict[str, Any] | None = None,
    ):
        """Context manager that traces an agent run.

        Usage:
            async with tracer.trace_agent_run("research", task, session_id) as span:
                result = await agent.run(task)
                span["output"] = result
        """
        if not self._enabled:
            yield {"_disabled": True}
            return

        client = self._get_client()
        if not client:
            yield {"_disabled": True}
            return

        run_meta = {
            "agent_name": agent_name,
            "session_id": session_id,
            **(metadata or {}),
        }

        start_time = time.time()
        run_id = None
        span_data: dict[str, Any] = {"metadata": run_meta}

        try:
            run = client.create_run(
                name=f"agent.{agent_name}",
                run_type="chain",
                inputs={"task": task},
                project_name=self.settings.langsmith_project,
                extra={"metadata": run_meta},
            )
            run_id = run.id if hasattr(run, "id") else None
        except Exception as exc:
            logger.debug("LangSmith create_run failed: %s", exc)

        yield span_data

        duration = time.time() - start_time
        try:
            if run_id:
                client.update_run(
                    run_id=run_id,
                    outputs=span_data.get("output", {}),
                    end_time=time.time(),
                    extra={
                        "duration_seconds": duration,
                        **span_data.get("metadata", {}),
                    },
                )
        except Exception as exc:
            logger.debug("LangSmith update_run failed: %s", exc)

    def trace_llm_call(
        self,
        model: str,
        messages: list[dict],
        response: Any,
        agent_name: str,
        session_id: str | None = None,
    ) -> None:
        """Trace a single LLM call with token usage."""
        if not self._enabled:
            return

        client = self._get_client()
        if not client:
            return

        usage = {}
        if hasattr(response, "usage") and response.usage:
            usage = {
                "prompt_tokens": getattr(response.usage, "prompt_tokens", 0),
                "completion_tokens": getattr(response.usage, "completion_tokens", 0),
                "total_tokens": getattr(response.usage, "total_tokens", 0),
            }

        try:
            client.create_run(
                name=f"llm.{model}",
                run_type="llm",
                inputs={"messages": [m.get("content", "")[:500] for m in messages]},
                outputs={"response": self._extract_preview(response)},
                project_name=self.settings.langsmith_project,
                extra={
                    "metadata": {
                        "model": model,
                        "agent_name": agent_name,
                        "session_id": session_id,
                        "usage": usage,
                    }
                },
            )
        except Exception as exc:
            logger.debug("LangSmith LLM trace failed: %s", exc)

    @staticmethod
    def _extract_preview(response: Any, max_len: int = 500) -> str:
        if hasattr(response, "choices"):
            text = response.choices[0].message.content or ""
        elif hasattr(response, "content"):
            text = getattr(response.content[0], "text", "") if response.content else ""
        else:
            text = str(response)
        return text[:max_len]

    def log_feedback(
        self,
        run_id: str,
        score: float,
        key: str = "quality",
        comment: str = "",
    ) -> None:
        """Log evaluation feedback for a traced run."""
        if not self._enabled:
            return
        client = self._get_client()
        if not client:
            return
        try:
            client.create_feedback(
                run_id=run_id,
                key=key,
                score=score,
                comment=comment,
            )
        except Exception as exc:
            logger.debug("LangSmith feedback failed: %s", exc)


# Singleton
_tracer: LangSmithTracer | None = None


def get_tracer() -> LangSmithTracer:
    global _tracer
    if _tracer is None:
        _tracer = LangSmithTracer()
    return _tracer
