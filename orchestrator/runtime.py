"""Shared state construction for every API entry point."""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator
from typing import Any

from orchestrator.langgraph_coordinator import AgentState


async def stream_graph_updates(
    graph: Any, initial_state: AgentState, timeout_seconds: int
) -> AsyncIterator[dict[str, Any]]:
    """Yield graph node updates and cancel execution at the configured deadline."""
    async with asyncio.timeout(timeout_seconds):
        async for update in graph.astream(initial_state, stream_mode="updates"):
            yield update


def make_initial_state(
    query: str,
    session_id: str = "default",
    rag_context: str = "",
    conversation_history: str = "",
) -> AgentState:
    """Create a fresh, bounded state object for one graph invocation."""
    return {
        "query": query,
        "session_id": session_id,
        "conversation_history": conversation_history[:4_000],
        "plan": [],
        "research_brief": "",
        "analysis": "",
        "tool_results": "",
        "rag_context": rag_context[:100_000],
        "draft_output": "",
        "final_output": "",
        "reflection_round": 0,
        "reflection_score": {},
        "reflection_verdict": "",
        "improvement_instructions": "",
        "critic_verdict": "",
        "critic_issues": [],
    }


def format_conversation_history(messages: list[dict[str, Any]]) -> str:
    """Format a small recent-turn window for reference in agent prompts."""
    recent = messages[-6:]
    return "\n".join(
        f"{message.get('role', 'unknown')}: {str(message.get('content', ''))[:500]}"
        for message in recent
    )


def public_run_result(state: AgentState) -> dict[str, Any]:
    """Return stable public metadata without exposing internal graph messages."""
    return {
        "final_output": state.get("final_output", ""),
        "reflection_rounds": state.get("reflection_round", 0),
        "reflection_score": state.get("reflection_score", {}),
        "critic_verdict": state.get("critic_verdict", ""),
        "plan": state.get("plan", []),
    }
