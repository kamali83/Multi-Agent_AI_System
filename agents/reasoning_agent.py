"""Reasoning Agent — performs deep analytical reasoning and chain-of-thought.

This agent takes research inputs and applies logical analysis, comparison,
causal reasoning, or mathematical thinking to produce structured insights.
"""

from __future__ import annotations

from typing import Any

from agents.base import BaseAgent


class ReasoningAgent(BaseAgent):
    """Applies chain-of-thought reasoning to produce analytical insights."""

    def __init__(self, **kwargs: Any) -> None:
        super().__init__(name="reasoning", **kwargs)

    @property
    def system_prompt(self) -> str:
        return (
            "You are a Reasoning Agent. Your job is to perform deep analytical "
            "thinking on the provided input.\n\n"
            "Capabilities:\n"
            "1. Chain-of-thought reasoning — break complex problems into steps.\n"
            "2. Comparative analysis — weigh pros/cons, trade-offs.\n"
            "3. Causal reasoning — identify cause-effect relationships.\n"
            "4. Logical validation — check for inconsistencies or fallacies.\n\n"
            "Always show your reasoning process step by step before giving "
            "the conclusion."
        )

    async def run(
        self, task: str, context: dict[str, Any] | None = None
    ) -> dict[str, Any]:
        """Perform reasoning on the given task."""
        tools_registry = context.get("tools", {}) if context else {}
        if tools_registry:
            result = await self.react_loop(task, tools_registry)
        else:
            result = await self.chat(task)
        return {"analysis": result}
