"""Tool Agent — executes structured tool calls (calculator, search, etc.).

This agent is the "hands" of the system.  It receives a task that requires
a concrete tool invocation and returns the raw result.
"""

from __future__ import annotations

from typing import Any

from agents.base import BaseAgent


class ToolAgent(BaseAgent):
    """Executes tool calls using the tools registry."""

    def __init__(self, **kwargs: Any) -> None:
        super().__init__(name="tool", **kwargs)

    @property
    def system_prompt(self) -> str:
        return (
            "You are a Tool Agent. Your job is to execute the requested "
            "operation using the tools available to you.\n\n"
            "Rules:\n"
            "1. Select the most appropriate tool for the task.\n"
            "2. Provide the correct parameters.\n"
            "3. Return the raw tool output along with a brief interpretation.\n"
            "4. If a tool fails, report the error clearly.\n"
            "5. Do NOT fabricate tool results — only report what tools return."
        )

    async def run(
        self, task: str, context: dict[str, Any] | None = None
    ) -> dict[str, Any]:
        """Execute a tool-based task."""
        tools_registry = context.get("tools", {}) if context else {}
        if tools_registry:
            result = await self.react_loop(task, tools_registry)
        else:
            result = await self.chat(task)
        return {"tool_result": result}
