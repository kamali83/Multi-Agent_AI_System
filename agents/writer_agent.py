"""Writer Agent — produces the final polished output.

This is typically the *last* agent in the pipeline. It takes the accumulated
context from research, reasoning, and tool agents and produces a clean,
user-facing response.

Supports revision mode: when improvement_instructions are provided in context,
the writer revises its previous draft addressing the feedback.
"""

from __future__ import annotations

from typing import Any

from agents.base import BaseAgent


class WriterAgent(BaseAgent):
    """Generates the final polished deliverable from aggregated context."""

    def __init__(self, **kwargs: Any) -> None:
        super().__init__(name="writer", **kwargs)

    @property
    def system_prompt(self) -> str:
        return (
            "You are a Writer Agent. Your job is to produce a clear, polished, "
            "well-structured final response from the information provided.\n\n"
            "Guidelines:\n"
            "1. Synthesise all inputs into a coherent narrative.\n"
            "2. Use clear structure: introduction, body, conclusion.\n"
            "3. Cite sources from research when available.\n"
            "4. Match the tone and format requested by the user.\n"
            "5. Be concise — eliminate redundancy and filler.\n"
            "6. If data is missing, state what is unknown rather than guessing.\n"
            "7. When given revision instructions, address EACH issue specifically."
        )

    async def run(
        self, task: str, context: dict[str, Any] | None = None
    ) -> dict[str, Any]:
        """Produce the final written output."""
        ctx = context or {}

        # Build enriched prompt with upstream results
        parts = [f"## Original Task\n{task}\n"]

        if "research_brief" in ctx:
            parts.append(f"## Research Brief\n{ctx['research_brief']}\n")
        if "analysis" in ctx:
            parts.append(f"## Analysis\n{ctx['analysis']}\n")
        if "tool_result" in ctx:
            parts.append(f"## Tool Results\n{ctx['tool_result']}\n")
        if "rag_context" in ctx:
            parts.append(f"## Retrieved Documents\n{ctx['rag_context']}\n")
        if "entity_context" in ctx:
            parts.append(f"## Known Entities\n{ctx['entity_context']}\n")
        if "conversation_context" in ctx:
            parts.append(f"## Previous Conversation\n{ctx['conversation_context']}\n")

        # Revision mode: include improvement instructions + previous draft
        if "improvement_instructions" in ctx and ctx["improvement_instructions"]:
            parts.append(ctx["improvement_instructions"])
            if "draft_output" in ctx:
                parts.append(f"## Previous Draft\n{ctx['draft_output']}\n")
                parts.append(
                    "Revise the draft above addressing all issues. "
                    "Return the COMPLETE revised output."
                )

        enriched_task = "\n".join(parts)
        result = await self.chat(enriched_task)
        return {"final_output": result}
