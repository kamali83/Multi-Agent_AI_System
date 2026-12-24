"""Quality scoring engine for evaluating agent outputs.

Provides structured, multi-dimensional quality assessment that the
Reflection Agent uses to decide whether an output needs improvement.

Dimensions
----------
1. Completeness — does it address all parts of the query?
2. Accuracy     — are facts plausible and internally consistent?
3. Clarity      — is the writing clear, well-structured, concise?
4. Coherence    — do sections follow logically?
5. Depth        — is analysis superficial or substantive?
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any


@dataclass
class QualityScore:
    """Structured quality assessment for a single output."""

    completeness: float = 0.0
    accuracy: float = 0.0
    clarity: float = 0.0
    coherence: float = 0.0
    depth: float = 0.0
    overall: float = 0.0
    issues: list[str] = field(default_factory=list)
    suggestions: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "completeness": round(self.completeness, 2),
            "accuracy": round(self.accuracy, 2),
            "clarity": round(self.clarity, 2),
            "coherence": round(self.coherence, 2),
            "depth": round(self.depth, 2),
            "overall": round(self.overall, 2),
            "issues": self.issues,
            "suggestions": self.suggestions,
        }


class QualityScorer:
    """Heuristic + LLM-based quality scoring for agent outputs."""

    # Dimension weights for overall score
    WEIGHTS = {
        "completeness": 0.25,
        "accuracy": 0.25,
        "clarity": 0.20,
        "coherence": 0.15,
        "depth": 0.15,
    }

    @staticmethod
    def heuristic_score(output: str, query: str) -> QualityScore:
        """Fast heuristic scoring based on text analysis.

        Used as a first pass before LLM-based evaluation.
        """
        score = QualityScore()
        text = output.strip()

        if not text:
            score.issues.append("Output is empty")
            return score

        # ── Completeness ─────────────────────────────────────────────────
        # Check if output references key terms from the query
        query_terms = set(re.findall(r"\w{4,}", query.lower()))
        output_terms = set(re.findall(r"\w{4,}", text.lower()))
        if query_terms:
            coverage = len(query_terms & output_terms) / len(query_terms)
            score.completeness = min(1.0, coverage + 0.2)  # bonus for existing content
        else:
            score.completeness = 0.7

        # ── Clarity ──────────────────────────────────────────────────────
        sentences = re.split(r"[.!?]+", text)
        sentences = [s.strip() for s in sentences if s.strip()]
        avg_sentence_len = (
            sum(len(s.split()) for s in sentences) / len(sentences) if sentences else 0
        )
        # Optimal sentence length: 15-25 words
        if 10 <= avg_sentence_len <= 30:
            score.clarity = 0.9
        elif avg_sentence_len < 5:
            score.clarity = 0.4
            score.issues.append("Sentences are too short / fragmentary")
        elif avg_sentence_len > 50:
            score.clarity = 0.5
            score.suggestions.append("Break long sentences into shorter ones")
        else:
            score.clarity = 0.7

        # Penalise if too short overall
        word_count = len(text.split())
        if word_count < 50:
            score.clarity = min(score.clarity, 0.5)
            score.issues.append(f"Output is very short ({word_count} words)")
        elif word_count > 3000:
            score.suggestions.append("Consider condensing — output is lengthy")

        # ── Coherence ────────────────────────────────────────────────────
        # Check for structural markers (headers, lists, paragraphs)
        has_headers = bool(re.search(r"^#{1,3}\s", text, re.MULTILINE))
        has_lists = bool(re.search(r"^[\-\*\d]+[.\)]\s", text, re.MULTILINE))
        has_paragraphs = text.count("\n\n") >= 1

        structure_score = sum([has_headers, has_lists, has_paragraphs]) / 3
        score.coherence = 0.5 + structure_score * 0.5

        # ── Depth ────────────────────────────────────────────────────────
        # Indicators of depth: examples, data, comparisons, caveats
        depth_indicators = [
            r"\bfor example\b",
            r"\bsuch as\b",
            r"\bcompared to\b",
            r"\bhowever\b",
            r"\bon the other hand\b",
            r"\bspecifically\b",
            r"\btrade-?off\b",
            r"\bpros?\s*(?:and|&)\s*cons?\b",
            r"\d+%",  # percentages
            r"\$\d+",  # dollar amounts
        ]
        depth_hits = sum(
            1 for pattern in depth_indicators if re.search(pattern, text, re.IGNORECASE)
        )
        score.depth = min(1.0, 0.3 + depth_hits * 0.12)

        # ── Accuracy (placeholder — LLM does real check) ─────────────────
        score.accuracy = 0.7  # default; LLM-based scorer refines this

        # ── Overall ──────────────────────────────────────────────────────
        score.overall = sum(
            getattr(score, dim) * weight for dim, weight in QualityScorer.WEIGHTS.items()
        )

        return score

    @staticmethod
    def parse_llm_score(raw_text: str) -> QualityScore:
        """Parse structured score from LLM output.

        Expected format:
        COMPLETENESS: 0.85
        ACCURACY: 0.90
        CLARITY: 0.80
        COHERENCE: 0.75
        DEPTH: 0.70
        ISSUES: issue 1; issue 2
        SUGGESTIONS: suggestion 1; suggestion 2
        """
        score = QualityScore()

        def extract_float(key: str, default: float = 0.5) -> float:
            match = re.search(rf"{key}:\s*([\d.]+)", raw_text, re.IGNORECASE)
            if match:
                return max(0.0, min(1.0, float(match.group(1))))
            return default

        score.completeness = extract_float("COMPLETENESS")
        score.accuracy = extract_float("ACCURACY")
        score.clarity = extract_float("CLARITY")
        score.coherence = extract_float("COHERENCE")
        score.depth = extract_float("DEPTH")

        issues_match = re.search(r"ISSUES?:\s*(.+)", raw_text, re.IGNORECASE)
        if issues_match:
            score.issues = [
                i.strip() for i in issues_match.group(1).split(";") if i.strip()
            ]

        suggestions_match = re.search(r"SUGGESTIONS?:\s*(.+)", raw_text, re.IGNORECASE)
        if suggestions_match:
            score.suggestions = [
                s.strip() for s in suggestions_match.group(1).split(";") if s.strip()
            ]

        score.overall = sum(
            getattr(score, dim) * weight
            for dim, weight in QualityScorer.WEIGHTS.items()
        )

        return score


# Convenience alias
scorer = QualityScorer()
