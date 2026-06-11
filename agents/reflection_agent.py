"""Reflection Agent — critiques and improves agent outputs.

This agent sits at the end of the pipeline and performs structured
self-reflection. It scores the Writer Agent's output across five quality
dimensions, identifies weaknesses, and either approves the output or
requests a revision with specific improvement instructions.

The reflection loop:
    1. Writer produces a draft
    2. Reflection Agent scores it (heuristic + LLM)
    3. If score >= threshold → approve, return improved version
    4. If score < threshold → generate critique, ask Writer to revise
    5. Repeat up to max_reflection_rounds
"""

from __future__ import annotations

import logging
from typing import Any

from agents.base import BaseAgent
from evaluation.scoring import QualityScorer

logger = logging.getLogger(__name__)


class ReflectionAgent(BaseAgent):
    """Critiques outputs and drives iterative improvement."""

    def __init__(self, **kwargs: Any) -> None:
        super().__init__(name="reflection", **kwargs)

    @property
    def system_prompt(self) -> str:
        return (
            "You are a Reflection Agent — a rigorous editor and quality "
            "reviewer. Your job is to evaluate the draft output from another "
            "AI agent and decide whether it meets the quality bar.\n\n"
            "You must respond in this EXACT format:\n\n"
            "COMPLETENESS: <0.0-1.0>\n"
            "ACCURACY: <0.0-1.0>\n"
            "CLARITY: <0.0-1.0>\n"
            "COHERENCE: <0.0-1.0>\n"
            "DEPTH: <0.0-1.0>\n"
            "ISSUES: <semicolon-separated list of specific problems>\n"
            "SUGGESTIONS: <semicolon-separated list of concrete fixes>\n"
            "VERDICT: APPROVE or REVISE\n\n"
            "Scoring guide:\n"
            "- 0.9-1.0: Excellent, production-ready\n"
            "- 0.7-0.9: Good, minor improvements possible\n"
            "- 0.5-0.7: Acceptable, needs work\n"
            "- 0.0-0.5: Poor, major revision needed\n\n"
            "Be strict but fair. Focus on: factual accuracy, completeness "
            "relative to the query, clarity of writing, logical coherence, "
            "and analytical depth. If VERDICT is REVISE, the ISSUES and "
            "SUGGESTIONS must be actionable."
        )

    async def run(
        self, task: str, context: dict[str, Any] | None = None
    ) -> dict[str, Any]:
        """Evaluate a draft output and return a structured critique.

        Expected context keys:
            - draft_output: the text to evaluate
            - original_query: the user's original request
            - reflection_round: current iteration number (default 1)
            - max_reflection_rounds: max allowed iterations
            - quality_threshold: minimum overall score to approve
        """
        draft = (context or {}).get("draft_output", task)
        original_query = (context or {}).get("original_query", task)
        current_round = (context or {}).get("reflection_round", 1)
        max_rounds = (context or {}).get("max_reflection_rounds", 3)
        threshold = (context or {}).get("quality_threshold", 0.75)

        # ── Pass 1: Heuristic scoring ────────────────────────────────────
        heuristic = QualityScorer.heuristic_score(draft, original_query)
        logger.info(
            "Reflection round %d — heuristic overall: %.2f",
            current_round,
            heuristic.overall,
        )

        # ── Pass 2: LLM-based deep review ───────────────────────────────
        review_prompt = (
            f"## Original Query\n{original_query}\n\n"
            f"## Draft Output (Round {current_round}/{max_rounds})\n{draft}\n\n"
            f"## Heuristic Pre-Score\n{heuristic.to_dict()}\n\n"
            f"Evaluate this draft and respond in the required format."
        )

        llm_review = await self.chat(review_prompt)
        llm_score = QualityScorer.parse_llm_score(llm_review)

        # ── Blend heuristic and LLM scores ───────────────────────────────
        final_score = _blend_scores(heuristic, llm_score)

        # ── Decision ─────────────────────────────────────────────────────
        is_final_round = current_round >= max_rounds
        passes_threshold = final_score["overall"] >= threshold

        if passes_threshold or is_final_round:
            verdict = "APPROVE"
            if is_final_round and not passes_threshold:
                logger.warning(
                    "Reflection reached max rounds (%d) with score %.2f — approving anyway",
                    max_rounds,
                    final_score["overall"],
                )
        else:
            verdict = "REVISE"

        # Build improvement instructions for the Writer
        improvement_instructions = ""
        if verdict == "REVISE":
            issues = final_score.get("issues", [])
            suggestions = final_score.get("suggestions", [])
            improvement_instructions = (
                "## Revision Instructions\n"
                "The following issues were identified:\n"
                + "\n".join(f"- {issue}" for issue in issues)
                + "\n\nPlease address these suggestions:\n"
                + "\n".join(f"- {sug}" for sug in suggestions)
            )

        logger.info(
            "Reflection round %d — verdict: %s, blended score: %.2f",
            current_round,
            verdict,
            final_score["overall"],
        )

        return {
            "reflection_score": final_score,
            "verdict": verdict,
            "improvement_instructions": improvement_instructions,
            "reflection_round": current_round,
            "llm_review": llm_review,
        }


def _blend_scores(heuristic: Any, llm_parsed: Any) -> dict[str, Any]:
    """Blend heuristic and LLM scores (60% LLM, 40% heuristic)."""
    dimensions = ["completeness", "accuracy", "clarity", "coherence", "depth"]
    blended: dict[str, Any] = {}

    for dim in dimensions:
        h_val = getattr(heuristic, dim, 0.5)
        l_val = getattr(llm_parsed, dim, 0.5)
        blended[dim] = round(l_val * 0.6 + h_val * 0.4, 3)

    # Merge issues and suggestions (LLM takes priority)
    blended["issues"] = list(
        dict.fromkeys(llm_parsed.issues + heuristic.issues)
    )  # deduplicate, preserve order
    blended["suggestions"] = list(
        dict.fromkeys(llm_parsed.suggestions + heuristic.suggestions)
    )

    # Weighted overall
    weights = QualityScorer.WEIGHTS
    blended["overall"] = sum(blended[dim] * weights[dim] for dim in dimensions)

    return blended
