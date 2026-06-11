"""Research Agent — gathers information from search tools and vector stores.

This agent is responsible for information retrieval: web search, internal
document search (RAG), and synthesising findings into a concise brief.
"""

from __future__ import annotations

from typing import Any

from agents.base import BaseAgent


class ResearchAgent(BaseAgent):
    """Performs research using available search tools and returns a brief."""

    def __init__(self, **kwargs: Any) -> None:
        super().__init__(name="research", **kwargs)

    @property
    def system_prompt(self) -> str:
        return (
            "You are a Research Agent. Your job is to gather relevant "
            "information on the given topic using the tools available to you.\n\n"
            "Guidelines:\n"
            "1. Use search tools to find authoritative, up-to-date sources.\n"
            "2. Extract key facts, statistics, and quotes.\n"
            "3. Synthesise findings into a structured research brief.\n"
            "4. Always cite sources when possible.\n"
            "5. If information is contradictory, note the discrepancy.\n\n"
            "Output format: a concise research brief with bullet points."
        )

    async def run(
        self, task: str, context: dict[str, Any] | None = None
    ) -> dict[str, Any]:
        """Run research and return findings."""
        tools_registry = context.get("tools", {}) if context else {}
        if tools_registry:
            result = await self.react_loop(task, tools_registry)
        else:
            result = await self.chat(task)
        return {"research_brief": result}
