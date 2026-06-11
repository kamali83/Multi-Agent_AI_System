"""Critic Agent — meta-level review that catches what reflection might miss.

While the Reflection Agent focuses on per-dimension scoring, the Critic
Agent performs a holistic "adversarial" review:
- Challenges assumptions and logic
- Checks for hallucinations or unsupported claims
- Evaluates whether the output actually answers the user's question
- Provides a final quality gate before output is delivered

This is the last agent in the pipeline before the response reaches the user.
"""

from __future__ import annotations

import logging
from typing import Any

from agents.base import BaseAgent

logger = logging.getLogger(__name__)


class CriticAgent(BaseAgent):
    """Meta-critic that performs adversarial quality review."""

    def __init__(self, **kwargs: Any) -> None:
        super().__init__(name="critic", **kwargs)

    @property
    def system_prompt(self) -> str:
        return (
            "You are a Critic Agent — an adversarial reviewer whose job is to "
            "find flaws that other reviewers might miss. You are skeptical, "
            "precise, and constructive.\n\n"
            "Your review checklist:\n"
            "1. HALLUCINATION CHECK — Are any claims unsupported or likely false?\n"
            "2. RELEVANCE CHECK — Does the output actually answer the original query?\n"
            "3. COMPLETENESS CHECK — Are there missing aspects the user expected?\n"
            "4. LOGIC CHECK — Are there logical fallacies or contradictions?\n"
            "5. QUALITY CHECK — Is this something a domain expert would approve?\n\n"
            "Respond in this format:\n\n"
            "HALLUCINATIONS: <list any unsupported claims, or 'None detected'>\n"
            "RELEVANCE: <0.0-1.0 score for how well it answers the query>\n"
            "MISSING: <list what's missing, or 'Nothing'>\n"
            "LOGIC_ERRORS: <list contradictions or fallacies, or 'None'>\n"
            "CRITICAL_ISSUES: <list showstoppers that MUST be fixed>\n"
            "VERDICT: PASS or FAIL\n\n"
            "Be strict. Only PASS if the output is genuinely good and the user "
            "would be satisfied. FAIL if there are critical issues."
        )

    async def run(
        self, task: str, context: dict[str, Any] | None = None
    ) -> dict[str, Any]:
        """Perform adversarial critique of the final output."""
        draft = (context or {}).get("final_output", task)
        original_query = (context or {}).get("original_query", task)
        reflection_score = (context or {}).get("reflection_score", {})

        critique_prompt = (
            f"## Original Query\n{original_query}\n\n"
            f"## Final Draft\n{draft}\n\n"
            f"## Reflection Agent Score\n{reflection_score}\n\n"
            f"Perform your adversarial review and respond in the required format."
        )

        raw_review = await self.chat(critique_prompt)

        # Parse verdict
        verdict = "PASS"
        if "VERDICT: FAIL" in raw_review.upper():
            verdict = "FAIL"

        # Parse relevance score
        import re

        relevance = 0.7
        rel_match = re.search(r"RELEVANCE:\s*([\d.]+)", raw_review, re.IGNORECASE)
        if rel_match:
            relevance = min(1.0, max(0.0, float(rel_match.group(1))))

        # Parse critical issues
        critical_issues = []
        crit_match = re.search(
            r"CRITICAL_ISSUES?:\s*(.+?)(?:\n|$)", raw_review, re.IGNORECASE
        )
        if crit_match:
            text = crit_match.group(1).strip()
            if text.lower() not in ("none", "none."):
                critical_issues = [i.strip() for i in text.split(";") if i.strip()]

        # Parse hallucinations
        hallucinations = []
        hall_match = re.search(
            r"HALLUCINATIONS?:\s*(.+?)(?:\n|$)", raw_review, re.IGNORECASE
        )
        if hall_match:
            text = hall_match.group(1).strip()
            if text.lower() not in ("none detected", "none", "n/a"):
                hallucinations = [h.strip() for h in text.split(";") if h.strip()]
                if hallucinations:
                    verdict = "FAIL"  # hallucinations always fail

        logger.info(
            "Critic verdict: %s (relevance: %.2f, hallucinations: %d, critical: %d)",
            verdict,
            relevance,
            len(hallucinations),
            len(critical_issues),
        )

        return {
            "critic_verdict": verdict,
            "critic_relevance": relevance,
            "critic_hallucinations": hallucinations,
            "critic_critical_issues": critical_issues,
            "critic_review": raw_review,
        }
