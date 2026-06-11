"""Planner Agent — decomposes a high-level goal into an ordered task plan.

This is the *first* agent in the pipeline.  It receives the user's raw
request and produces a structured execution plan (JSON list of sub-tasks)
that the orchestrator hands to downstream agents.
"""

from __future__ import annotations

import json
from typing import Any

from agents.base import BaseAgent


class PlannerAgent(BaseAgent):
    """Breaks complex goals into a sequence of atomic sub-tasks."""

    def __init__(self, **kwargs: Any) -> None:
        super().__init__(name="planner", **kwargs)

    @property
    def system_prompt(self) -> str:
        return (
            "You are a Planner Agent. Your job is to decompose a complex user "
            "goal into a clear, ordered list of sub-tasks. Each sub-task must "
            "specify:\n"
            "  - id: sequential number\n"
            "  - agent: which specialist agent should execute it "
            "(research, reasoning, tool, writer)\n"
            "  - description: what the agent must do\n"
            "  - depends_on: list of task ids that must finish first (or [])\n\n"
            "Return ONLY valid JSON — a list of task objects. "
            "Do not add commentary."
        )

    async def run(
        self, task: str, context: dict[str, Any] | None = None
    ) -> dict[str, Any]:
        """Produce an execution plan for the given goal."""
        plan_text = await self.chat(task)
        try:
            plan = json.loads(plan_text)
        except json.JSONDecodeError:
            plan = [{"id": 1, "agent": "writer", "description": task, "depends_on": []}]
        return {"plan": plan, "raw_response": plan_text}
