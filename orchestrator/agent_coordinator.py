"""Agent Coordinator — the orchestrator that runs the multi-agent pipeline.

Architecture (Self-Improving)
-----------------------------
User Query
     │
     ▼
Planner Agent ──── decomposes goal into sub-tasks
     │
     ▼
Research Agent ─── RAG + web search
     │
     ▼
Reasoning Agent ── chain-of-thought analysis
     │
     ▼
Writer Agent ───── produces draft output
     │
     ▼
Reflection Agent ─ scores & critiques (loops back to Writer if below threshold)
     │                │
     │   ┌────────────┘  (REVISE → Writer with improvement instructions)
     │   │
     ▼
Critic Agent ───── adversarial final gate (PASS/FAIL)
     │
     ▼
Improved Final Answer

Supports:
- Iterative reflection loop (max N rounds)
- Quality-gated approval (configurable threshold)
- Critic agent for adversarial review
- RAG pipeline for document retrieval
- Multi-layer memory (short-term, session, long-term, entity)
- SSE streaming with reflection events
"""

from __future__ import annotations

import asyncio
import logging
import uuid
from typing import Any

from agents import (
    CriticAgent,
    PlannerAgent,
    ReasoningAgent,
    ReflectionAgent,
    ResearchAgent,
    ToolAgent,
    WriterAgent,
)
from agents.base import BaseAgent
from config.settings import get_settings
from memory.entity_memory import EntityMemory
from memory.memory_manager import MemoryManager
from memory.redis_memory import RedisMemory
from observability.langsmith_tracer import get_tracer
from tools import get_tools_registry
from vectorstore.faiss_store import FAISSVectorStore
from vectorstore.rag_pipeline import RAGPipeline

logger = logging.getLogger(__name__)


# Registry mapping agent name → class
AGENT_REGISTRY: dict[str, type[BaseAgent]] = {
    "planner": PlannerAgent,
    "research": ResearchAgent,
    "reasoning": ReasoningAgent,
    "tool": ToolAgent,
    "writer": WriterAgent,
    "reflection": ReflectionAgent,
    "critic": CriticAgent,
}


class AgentCoordinator:
    """Orchestrates the self-improving multi-agent pipeline."""

    def __init__(self) -> None:
        self.settings = get_settings()

        # Memory layers
        self.redis_memory = RedisMemory()
        self.vector_store = FAISSVectorStore()
        self.rag_pipeline = RAGPipeline(self.vector_store)
        self.entity_memory = EntityMemory()
        self.memory = MemoryManager(
            redis_memory=self.redis_memory,
            vector_store=self.vector_store,
        )

        # Tools and agents
        self.tools = get_tools_registry()
        self._agents: dict[str, BaseAgent] = {}
        self.tracer = get_tracer()

    def _get_agent(self, name: str) -> BaseAgent:
        """Lazy-init and cache agent instances."""
        if name not in self._agents:
            cls = AGENT_REGISTRY.get(name)
            if cls is None:
                raise ValueError(f"Unknown agent: {name}")
            self._agents[name] = cls()
        return self._agents[name]

    # ── main entry point ─────────────────────────────────────────────────
    async def run(
        self,
        goal: str,
        session_id: str | None = None,
        *,
        mode: str = "full",
    ) -> dict[str, Any]:
        """Run the full multi-agent pipeline with reflection loop.

        Parameters
        ----------
        goal : str
            The user's high-level request.
        session_id : str, optional
            If provided, conversation turns are persisted in Redis.
        mode : str
            "full"     — planner → execute plan → writer → reflect → critic
            "direct"   — skip planner, send goal straight to writer
            "research" — research → writer → reflect
        """
        session_id = session_id or str(uuid.uuid4())
        context: dict[str, Any] = {"goal": goal, "session_id": session_id}
        timeout = self.settings.agent_timeout_seconds

        try:
            result = await asyncio.wait_for(
                self._execute_pipeline(goal, context, mode, session_id),
                timeout=timeout,
            )
            # Save to memory layers
            await self.memory.add_message(session_id, "coordinator", "user", goal)
            await self.memory.add_message(
                session_id, "coordinator", "assistant", result.get("final_output", "")
            )
            return result

        except asyncio.TimeoutError:
            logger.error(
                "Pipeline timed out after %ds for session %s", timeout, session_id
            )
            return {"error": "Pipeline timed out", "session_id": session_id}
        except Exception as exc:
            logger.exception("Pipeline failed: %s", exc)
            return {"error": str(exc), "session_id": session_id}

    # ── pipeline execution ───────────────────────────────────────────────
    async def _execute_pipeline(
        self, goal: str, context: dict[str, Any], mode: str, session_id: str
    ) -> dict[str, Any]:
        """Core pipeline logic with reflection loop."""
        tools_ctx = {"tools": self.tools}

        # Inject RAG context
        rag_context = await self.rag_pipeline.retrieve_and_format(goal)
        if rag_context:
            tools_ctx["rag_context"] = rag_context
            logger.info("Injected RAG context (%d chars)", len(rag_context))

        # Inject entity memory context
        entity_ctx = await self.entity_memory.get_entity_context(session_id, goal)
        if entity_ctx:
            tools_ctx["entity_context"] = entity_ctx

        # Inject conversation memory
        memory_ctx = await self.memory.get_context(
            session_id, "coordinator", query=goal
        )
        if memory_ctx:
            tools_ctx["conversation_context"] = memory_ctx

        if mode == "direct":
            return await self._run_direct(goal, context, tools_ctx, session_id)

        # ── Step 1: Plan ─────────────────────────────────────────────────
        plan = await self._run_planner(goal, session_id)

        if mode == "research":
            return await self._run_research_mode(
                goal, context, tools_ctx, plan, session_id
            )

        # ── Step 2: Execute plan in dependency order ─────────────────────
        await self._execute_plan(plan, goal, context, tools_ctx, session_id)

        # ── Step 3: Write + Reflect loop ─────────────────────────────────
        result = await self._write_with_reflection(goal, context, tools_ctx, session_id)

        return {"session_id": session_id, "plan": plan, **result}

    # ── pipeline modes ───────────────────────────────────────────────────
    async def _run_direct(
        self,
        goal: str,
        context: dict[str, Any],
        tools_ctx: dict[str, Any],
        session_id: str,
    ) -> dict[str, Any]:
        """Direct mode: writer only, with reflection."""
        async with self.tracer.trace_agent_run("writer", goal, session_id) as span:
            writer = self._get_agent("writer")
            result = await writer.run(goal, context={**context, **tools_ctx})
            span["output"] = result

        # Reflection pass even in direct mode
        result = await self._reflect_and_improve(goal, result, tools_ctx, session_id)
        return {"session_id": session_id, **result}

    async def _run_research_mode(
        self,
        goal: str,
        context: dict[str, Any],
        tools_ctx: dict[str, Any],
        plan: list[dict],
        session_id: str,
    ) -> dict[str, Any]:
        """Research mode: research → writer → reflect."""
        async with self.tracer.trace_agent_run("research", goal, session_id) as span:
            researcher = self._get_agent("research")
            research_result = await researcher.run(goal, context=tools_ctx)
            context.update(research_result)
            span["output"] = research_result

        result = await self._write_with_reflection(goal, context, tools_ctx, session_id)
        return {"session_id": session_id, "plan": plan, **result}

    # ── planner ──────────────────────────────────────────────────────────
    async def _run_planner(self, goal: str, session_id: str) -> list[dict[str, Any]]:
        """Run the planner agent and return the task plan."""
        async with self.tracer.trace_agent_run("planner", goal, session_id) as span:
            planner = self._get_agent("planner")
            plan_result = await planner.run(goal)
            plan = plan_result.get("plan", [])
            span["output"] = plan_result
        logger.info("Plan generated with %d tasks", len(plan))
        return plan

    # ── plan execution ───────────────────────────────────────────────────
    async def _execute_plan(
        self,
        plan: list[dict[str, Any]],
        goal: str,
        context: dict[str, Any],
        tools_ctx: dict[str, Any],
        session_id: str,
    ) -> None:
        """Execute plan tasks in dependency order."""
        task_results: dict[int, dict[str, Any]] = {}
        sorted_tasks = sorted(plan, key=lambda t: len(t.get("depends_on", [])))

        for task_def in sorted_tasks:
            task_id = task_def.get("id", 0)
            agent_name = task_def.get("agent", "writer")
            task_desc = task_def.get("description", goal)
            deps = task_def.get("depends_on", [])

            dep_context = {**tools_ctx}
            for dep_id in deps:
                if dep_id in task_results:
                    dep_context.update(task_results[dep_id])

            async with self.tracer.trace_agent_run(
                agent_name,
                task_desc,
                session_id,
                metadata={"task_id": task_id},
            ) as span:
                agent = self._get_agent(agent_name)
                logger.info("Running task %d with %s agent", task_id, agent_name)
                result = await agent.run(task_desc, context=dep_context)
                span["output"] = result

            task_results[task_id] = result
            context.update(result)

    # ── reflection loop ──────────────────────────────────────────────────
    async def _write_with_reflection(
        self,
        goal: str,
        context: dict[str, Any],
        tools_ctx: dict[str, Any],
        session_id: str,
    ) -> dict[str, Any]:
        """Writer → Reflection → (loop) → Critic → final output."""
        # ── Initial draft ────────────────────────────────────────────────
        async with self.tracer.trace_agent_run("writer", goal, session_id) as span:
            writer = self._get_agent("writer")
            draft_result = await writer.run(goal, context={**context, **tools_ctx})
            span["output"] = draft_result

        return await self._reflect_and_improve(
            goal,
            draft_result,
            tools_ctx,
            session_id,
            extra_context=context,
        )

    async def _reflect_and_improve(
        self,
        goal: str,
        draft_result: dict[str, Any],
        tools_ctx: dict[str, Any],
        session_id: str,
        extra_context: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Iterative reflection loop that improves the draft until quality threshold is met."""
        max_rounds = self.settings.max_reflection_rounds
        threshold = self.settings.quality_threshold

        current_draft = draft_result.get("final_output", "")
        reflection_history: list[dict[str, Any]] = []

        for round_num in range(1, max_rounds + 1):
            # ── Reflect ──────────────────────────────────────────────────
            reflect_ctx = {
                "draft_output": current_draft,
                "original_query": goal,
                "reflection_round": round_num,
                "max_reflection_rounds": max_rounds,
                "quality_threshold": threshold,
            }
            async with self.tracer.trace_agent_run(
                "reflection",
                goal,
                session_id,
                metadata={"round": round_num},
            ) as span:
                reflector = self._get_agent("reflection")
                reflection = await reflector.run(goal, context=reflect_ctx)
                span["output"] = reflection

            reflection_history.append(reflection)
            verdict = reflection.get("verdict", "APPROVE")
            score = reflection.get("reflection_score", {})
            overall = score.get("overall", 0.0)

            logger.info(
                "Reflection round %d/%d: verdict=%s, score=%.2f",
                round_num,
                max_rounds,
                verdict,
                overall,
            )

            if verdict == "APPROVE":
                logger.info("Output approved after %d round(s)", round_num)
                break

            # ── Revise ───────────────────────────────────────────────────
            revision_ctx = {
                **(tools_ctx or {}),
                **(extra_context or {}),
                "improvement_instructions": reflection.get(
                    "improvement_instructions", ""
                ),
                "draft_output": current_draft,
                "reflection_score": score,
            }
            async with self.tracer.trace_agent_run(
                "writer",
                goal,
                session_id,
                metadata={"revision_round": round_num + 1},
            ) as span:
                writer = self._get_agent("writer")
                revision = await writer.run(goal, context=revision_ctx)
                current_draft = revision.get("final_output", current_draft)
                span["output"] = revision

        # ── Critic gate ──────────────────────────────────────────────────
        critic_result: dict[str, Any] = {}
        if self.settings.enable_critic:
            critic_ctx = {
                "final_output": current_draft,
                "original_query": goal,
                "reflection_score": (
                    reflection_history[-1].get("reflection_score", {})
                    if reflection_history
                    else {}
                ),
            }
            async with self.tracer.trace_agent_run("critic", goal, session_id) as span:
                critic = self._get_agent("critic")
                critic_result = await critic.run(goal, context=critic_ctx)
                span["output"] = critic_result

            if critic_result.get("critic_verdict") == "FAIL":
                logger.warning(
                    "Critic flagged issues: %s",
                    critic_result.get("critic_critical_issues", []),
                )
                # One final revision pass if critic fails
                fix_ctx = {
                    **(tools_ctx or {}),
                    "improvement_instructions": (
                        "## Critical Issues from Critic Review\n"
                        + "\n".join(
                            f"- {i}"
                            for i in critic_result.get("critic_critical_issues", [])
                        )
                        + "\n\n## Hallucinations Detected\n"
                        + "\n".join(
                            f"- {h}"
                            for h in critic_result.get("critic_hallucinations", [])
                        )
                        + "\n\nFix all issues above and return the corrected output."
                    ),
                    "draft_output": current_draft,
                }
                async with self.tracer.trace_agent_run(
                    "writer",
                    goal,
                    session_id,
                    metadata={"critic_fix": True},
                ) as span:
                    writer = self._get_agent("writer")
                    fix_result = await writer.run(goal, context=fix_ctx)
                    current_draft = fix_result.get("final_output", current_draft)
                    span["output"] = fix_result

        return {
            "final_output": current_draft,
            "reflection_history": reflection_history,
            "reflection_rounds": len(reflection_history),
            "critic_review": critic_result,
        }

    # ── streaming entry point ────────────────────────────────────────────
    async def run_streaming(
        self,
        goal: str,
        session_id: str | None = None,
        *,
        mode: str = "full",
    ):
        """Yield events as each agent completes (for SSE).

        Yields dicts with keys: agent, status, output (or error).
        Includes reflection and critic events.
        """
        session_id = session_id or str(uuid.uuid4())
        context: dict[str, Any] = {"goal": goal, "session_id": session_id}
        tools_ctx = {"tools": self.tools}

        # Inject context
        rag_context = await self.rag_pipeline.retrieve_and_format(goal)
        if rag_context:
            tools_ctx["rag_context"] = rag_context

        memory_ctx = await self.memory.get_context(
            session_id, "coordinator", query=goal
        )
        if memory_ctx:
            tools_ctx["conversation_context"] = memory_ctx

        if mode == "direct":
            async for event in self._stream_with_reflection(
                goal, context, tools_ctx, session_id
            ):
                yield event
            return

        # Plan
        yield {"agent": "planner", "status": "running"}
        plan = await self._run_planner(goal, session_id)
        yield {"agent": "planner", "status": "done", "plan": plan}

        if mode == "research":
            yield {"agent": "research", "status": "running"}
            researcher = self._get_agent("research")
            research_result = await researcher.run(goal, context=tools_ctx)
            context.update(research_result)
            yield {"agent": "research", "status": "done", **research_result}

            async for event in self._stream_with_reflection(
                goal, context, tools_ctx, session_id
            ):
                yield event
            return

        # Execute plan
        task_results: dict[int, dict[str, Any]] = {}
        sorted_tasks = sorted(plan, key=lambda t: len(t.get("depends_on", [])))

        for task_def in sorted_tasks:
            task_id = task_def.get("id", 0)
            agent_name = task_def.get("agent", "writer")
            task_desc = task_def.get("description", goal)
            deps = task_def.get("depends_on", [])

            dep_context = {**tools_ctx}
            for dep_id in deps:
                if dep_id in task_results:
                    dep_context.update(task_results[dep_id])

            yield {"agent": agent_name, "task_id": task_id, "status": "running"}
            agent = self._get_agent(agent_name)
            result = await agent.run(task_desc, context=dep_context)
            task_results[task_id] = result
            context.update(result)
            yield {"agent": agent_name, "task_id": task_id, "status": "done", **result}

        # Write + reflect stream
        async for event in self._stream_with_reflection(
            goal, context, tools_ctx, session_id
        ):
            yield event

    async def _stream_with_reflection(
        self,
        goal: str,
        context: dict[str, Any],
        tools_ctx: dict[str, Any],
        session_id: str,
    ):
        """Stream writer → reflection → critic events."""
        max_rounds = self.settings.max_reflection_rounds
        threshold = self.settings.quality_threshold

        # Initial draft
        yield {"agent": "writer", "status": "running", "phase": "draft"}
        writer = self._get_agent("writer")
        draft_result = await writer.run(goal, context={**context, **tools_ctx})
        current_draft = draft_result.get("final_output", "")
        yield {
            "agent": "writer",
            "status": "done",
            "phase": "draft",
            "output": current_draft,
        }

        # Reflection loop
        for round_num in range(1, max_rounds + 1):
            yield {"agent": "reflection", "status": "running", "round": round_num}
            reflect_ctx = {
                "draft_output": current_draft,
                "original_query": goal,
                "reflection_round": round_num,
                "max_reflection_rounds": max_rounds,
                "quality_threshold": threshold,
            }
            reflector = self._get_agent("reflection")
            reflection = await reflector.run(goal, context=reflect_ctx)
            yield {
                "agent": "reflection",
                "status": "done",
                "round": round_num,
                **reflection,
            }

            if reflection.get("verdict") == "APPROVE":
                break

            # Revision
            yield {
                "agent": "writer",
                "status": "running",
                "phase": "revision",
                "round": round_num,
            }
            revision_ctx = {
                **tools_ctx,
                **context,
                "improvement_instructions": reflection.get(
                    "improvement_instructions", ""
                ),
                "draft_output": current_draft,
            }
            revision = await writer.run(goal, context=revision_ctx)
            current_draft = revision.get("final_output", current_draft)
            yield {
                "agent": "writer",
                "status": "done",
                "phase": "revision",
                "round": round_num,
                "output": current_draft,
            }

        # Critic gate
        if self.settings.enable_critic:
            yield {"agent": "critic", "status": "running"}
            critic_ctx = {
                "final_output": current_draft,
                "original_query": goal,
            }
            critic = self._get_agent("critic")
            critic_result = await critic.run(goal, context=critic_ctx)
            yield {"agent": "critic", "status": "done", **critic_result}

            if critic_result.get("critic_verdict") == "FAIL":
                yield {"agent": "writer", "status": "running", "phase": "critic-fix"}
                fix_ctx = {
                    **tools_ctx,
                    "improvement_instructions": (
                        "Fix these critical issues:\n"
                        + "\n".join(
                            f"- {i}"
                            for i in critic_result.get("critic_critical_issues", [])
                        )
                    ),
                    "draft_output": current_draft,
                }
                fix_result = await writer.run(goal, context=fix_ctx)
                current_draft = fix_result.get("final_output", current_draft)
                yield {
                    "agent": "writer",
                    "status": "done",
                    "phase": "critic-fix",
                    "output": current_draft,
                }

        # Final
        yield {"agent": "coordinator", "status": "done", "final_output": current_draft}
        await self.memory.add_message(
            session_id, "coordinator", "assistant", current_draft
        )

    # ── document operations ──────────────────────────────────────────────
    async def ingest_document(
        self, file_path: str, metadata: dict | None = None
    ) -> int:
        """Ingest a document into the RAG pipeline."""
        return await self.rag_pipeline.ingest_file(file_path, metadata)

    async def search_documents(self, query: str, k: int = 5) -> list[dict[str, Any]]:
        """Search ingested documents."""
        return await self.rag_pipeline.search(query, k=k)

    # ── lifecycle ────────────────────────────────────────────────────────
    async def shutdown(self) -> None:
        await self.redis_memory.close()
        self.vector_store.persist()
        self._agents.clear()
