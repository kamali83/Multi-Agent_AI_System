"""LangGraph Multi-Agent System with Ollama (Llama 3).

Architecture (all local, all free):
    User Query
         │
         ▼
    LangGraph State Machine
         │
         ├──→ Planner Node    (decompose goal)
         ├──→ Research Node   (RAG retrieval)
         ├──→ Reasoning Node  (chain-of-thought)
         ├──→ Writer Node     (generate output)
         ├──→ Reflection Node (score + critique)
         └──→ Critic Node     (adversarial gate)
         │
         ▼
    Final Response

LangGraph manages the state transitions, conditional routing, and
loop-back logic — replacing the manual orchestrator with a proper
state machine graph.
"""

from __future__ import annotations

import json
import logging
import operator
from typing import Annotated, Any, TypedDict

from langgraph.graph import END, START, StateGraph
from langgraph.graph.state import CompiledStateGraph

from config.ollama_config import OllamaClient, get_ollama_settings

logger = logging.getLogger(__name__)


# ═══════════════════════════════════════════════════════════════════════════
# State Definition
# ═══════════════════════════════════════════════════════════════════════════


class AgentState(TypedDict):
    """Shared state that flows through every node in the graph."""

    # Input
    query: str
    session_id: str

    # Planning
    plan: list[dict[str, Any]]
    current_task_index: int

    # Agent outputs (accumulated)
    research_brief: str
    analysis: str
    tool_results: str
    rag_context: str

    # Draft & reflection
    draft_output: str
    final_output: str
    reflection_round: int
    reflection_score: dict[str, Any]
    reflection_verdict: str
    improvement_instructions: str

    # Critic
    critic_verdict: str
    critic_issues: list[str]

    # Metadata
    iteration_count: int
    messages: Annotated[list[dict[str, str]], operator.add]
    errors: list[str]


# ═══════════════════════════════════════════════════════════════════════════
# Node Functions (each node is an async function that reads/writes state)
# ═══════════════════════════════════════════════════════════════════════════


async def planner_node(state: AgentState) -> dict[str, Any]:
    """Decompose the user query into a structured task plan."""
    logger.info("PLANNER: Decomposing query")
    client = OllamaClient()

    system = (
        "You are a Planner. Decompose the user's goal into 2-4 sub-tasks.\n"
        "Return ONLY a JSON array of objects with fields: id (int), agent "
        "(one of: research, reasoning, writer), description (string), "
        "depends_on (list of task ids or []).\n"
        "No explanation, just JSON."
    )

    try:
        result = await client.generate(state["query"], system=system)
        # Parse JSON from response
        plan = _extract_json(result)
        if not plan:
            plan = [
                {
                    "id": 1,
                    "agent": "research",
                    "description": state["query"],
                    "depends_on": [],
                },
                {
                    "id": 2,
                    "agent": "reasoning",
                    "description": "Analyze findings",
                    "depends_on": [1],
                },
                {
                    "id": 3,
                    "agent": "writer",
                    "description": "Write final answer",
                    "depends_on": [1, 2],
                },
            ]
        await client.close()
    except Exception as exc:
        logger.error("Planner failed: %s", exc)
        plan = [
            {
                "id": 1,
                "agent": "research",
                "description": state["query"],
                "depends_on": [],
            },
            {
                "id": 2,
                "agent": "writer",
                "description": "Write answer",
                "depends_on": [1],
            },
        ]
        await client.close()

    return {
        "plan": plan,
        "current_task_index": 0,
        "iteration_count": 0,
        "messages": [{"role": "system", "content": f"Plan: {json.dumps(plan)}"}],
    }


async def research_node(state: AgentState) -> dict[str, Any]:
    """Research using RAG context + LLM synthesis."""
    logger.info("RESEARCH: Gathering information")
    client = OllamaClient()

    # Get current task description
    task_desc = _get_current_task_description(state, "research")

    # RAG context will be injected by the coordinator
    rag_ctx = state.get("rag_context", "")

    system = (
        "You are a Research Agent. Gather and synthesize information on the topic.\n"
        "Provide a structured research brief with key findings, facts, and sources.\n"
        "Use the provided context if available."
    )

    prompt = (
        f"Topic: {task_desc}\n\nContext: {rag_ctx}"
        if rag_ctx
        else f"Topic: {task_desc}"
    )

    try:
        result = await client.generate(prompt, system=system)
        await client.close()
    except Exception as exc:
        logger.error("Research failed: %s", exc)
        result = f"Research unavailable: {exc}"
        await client.close()

    return {
        "research_brief": result,
        "messages": [{"role": "assistant", "content": f"Research: {result[:500]}..."}],
    }


async def reasoning_node(state: AgentState) -> dict[str, Any]:
    """Perform chain-of-thought analysis."""
    logger.info("REASONING: Analyzing")
    client = OllamaClient()

    task_desc = _get_current_task_description(state, "reasoning")
    research = state.get("research_brief", "")

    system = (
        "You are a Reasoning Agent. Perform deep analytical thinking.\n"
        "Show step-by-step reasoning before your conclusion.\n"
        "Consider pros/cons, trade-offs, and edge cases."
    )

    prompt = (
        f"Task: {task_desc}\n\nResearch Brief:\n{research}"
        if research
        else f"Task: {task_desc}"
    )

    try:
        result = await client.generate(prompt, system=system)
        await client.close()
    except Exception as exc:
        logger.error("Reasoning failed: %s", exc)
        result = f"Analysis unavailable: {exc}"
        await client.close()

    return {
        "analysis": result,
        "messages": [{"role": "assistant", "content": f"Analysis: {result[:500]}..."}],
    }


async def writer_node(state: AgentState) -> dict[str, Any]:
    """Generate the draft output from all accumulated context."""
    logger.info("WRITER: Generating output")
    client = OllamaClient()

    system = (
        "You are a Writer Agent. Produce a clear, well-structured, "
        "polished response from the information provided.\n"
        "Use clear structure with headers, bullet points, and a conclusion.\n"
        "Be concise and eliminate redundancy."
    )

    # Build enriched prompt
    parts = [f"## Original Query\n{state['query']}\n"]

    if state.get("research_brief"):
        parts.append(f"## Research\n{state['research_brief']}\n")
    if state.get("analysis"):
        parts.append(f"## Analysis\n{state['analysis']}\n")
    if state.get("rag_context"):
        parts.append(f"## Retrieved Documents\n{state['rag_context']}\n")

    # Revision mode
    if state.get("improvement_instructions"):
        parts.append(f"## Revision Instructions\n{state['improvement_instructions']}\n")
        if state.get("draft_output"):
            parts.append(f"## Previous Draft\n{state['draft_output']}\n")
            parts.append(
                "Revise the draft addressing all issues. Return the COMPLETE revised output."
            )

    prompt = "\n".join(parts)

    try:
        result = await client.generate(prompt, system=system)
        await client.close()
    except Exception as exc:
        logger.error("Writer failed: %s", exc)
        result = f"Writing failed: {exc}"
        await client.close()

    return {
        "draft_output": result,
        "final_output": result,
        "messages": [
            {"role": "assistant", "content": f"Draft ready ({len(result)} chars)"}
        ],
    }


async def reflection_node(state: AgentState) -> dict[str, Any]:
    """Score the draft and decide APPROVE or REVISE."""
    logger.info(
        "REFLECTION: Scoring output (round %d)", state.get("reflection_round", 1) + 1
    )
    client = OllamaClient()

    system = (
        "You are a Reflection Agent — a rigorous quality reviewer.\n"
        "Evaluate the draft and respond in EXACTLY this format:\n\n"
        "COMPLETENESS: <0.0-1.0>\n"
        "ACCURACY: <0.0-1.0>\n"
        "CLARITY: <0.0-1.0>\n"
        "COHERENCE: <0.0-1.0>\n"
        "DEPTH: <0.0-1.0>\n"
        "ISSUES: <semicolon-separated problems>\n"
        "SUGGESTIONS: <semicolon-separated fixes>\n"
        "VERDICT: APPROVE or REVISE\n\n"
        "Be strict. Only APPROVE if genuinely good."
    )

    prompt = (
        f"## Original Query\n{state['query']}\n\n"
        f"## Draft\n{state.get('draft_output', '')}\n\n"
        f"Evaluate this draft."
    )

    try:
        result = await client.generate(prompt, system=system)
        await client.close()
    except Exception as exc:
        logger.error("Reflection failed: %s", exc)
        result = "VERDICT: APPROVE"
        await client.close()

    # Parse scores
    score = _parse_reflection_scores(result)
    verdict = "REVISE" if "VERDICT: REVISE" in result.upper() else "APPROVE"

    current_round = state.get("reflection_round", 0) + 1

    # Build improvement instructions if revising
    improvement = ""
    if verdict == "REVISE":
        issues = score.get("issues", [])
        suggestions = score.get("suggestions", [])
        improvement = (
            "## Revision Instructions\n"
            + "\n".join(f"- {i}" for i in issues)
            + "\n\nFix these:\n"
            + "\n".join(f"- {s}" for s in suggestions)
        )

    return {
        "reflection_score": score,
        "reflection_verdict": verdict,
        "reflection_round": current_round,
        "improvement_instructions": improvement,
        "messages": [
            {
                "role": "system",
                "content": f"Reflection round {current_round}: {verdict} (score: {score.get('overall', 0):.2f})",
            }
        ],
    }


async def critic_node(state: AgentState) -> dict[str, Any]:
    """Adversarial final review — hallucination check, relevance, logic."""
    logger.info("CRITIC: Adversarial review")
    client = OllamaClient()

    system = (
        "You are a Critic Agent — an adversarial reviewer.\n"
        "Check for:\n"
        "1. HALLUCINATIONS: unsupported or false claims\n"
        "2. RELEVANCE: does it answer the query? (0.0-1.0)\n"
        "3. MISSING: what's missing?\n"
        "4. LOGIC_ERRORS: contradictions or fallacies\n"
        "5. CRITICAL_ISSUES: showstoppers\n\n"
        "Format:\n"
        "HALLUCINATIONS: <list or 'None detected'>\n"
        "RELEVANCE: <0.0-1.0>\n"
        "MISSING: <list or 'Nothing'>\n"
        "LOGIC_ERRORS: <list or 'None'>\n"
        "CRITICAL_ISSUES: <list or 'None'>\n"
        "VERDICT: PASS or FAIL"
    )

    prompt = (
        f"## Query\n{state['query']}\n\n"
        f"## Output\n{state.get('final_output', '')}\n\n"
        f"Review this output."
    )

    try:
        result = await client.generate(prompt, system=system)
        await client.close()
    except Exception as exc:
        logger.error("Critic failed: %s", exc)
        result = "VERDICT: PASS"
        await client.close()

    verdict = "FAIL" if "VERDICT: FAIL" in result.upper() else "PASS"

    # Parse critical issues
    critical = []
    import re

    crit_match = re.search(r"CRITICAL_ISSUES?:\s*(.+?)(?:\n|$)", result, re.IGNORECASE)
    if crit_match:
        text = crit_match.group(1).strip()
        if text.lower() not in ("none", "none."):
            critical = [i.strip() for i in text.split(";") if i.strip()]

    # Parse hallucinations
    hallucinations = []
    hall_match = re.search(r"HALLUCINATIONS?:\s*(.+?)(?:\n|$)", result, re.IGNORECASE)
    if hall_match:
        text = hall_match.group(1).strip()
        if text.lower() not in ("none detected", "none"):
            hallucinations = [h.strip() for h in text.split(";") if h.strip()]
            if hallucinations:
                verdict = "FAIL"

    return {
        "critic_verdict": verdict,
        "critic_issues": critical + hallucinations,
        "messages": [{"role": "system", "content": f"Critic: {verdict}"}],
    }


# ═══════════════════════════════════════════════════════════════════════════
# Conditional Routing Functions
# ═══════════════════════════════════════════════════════════════════════════


def should_continue_plan(state: AgentState) -> str:
    """Route to the next task in the plan, or to writer if plan is done."""
    plan = state.get("plan", [])
    current = state.get("current_task_index", 0)

    if current >= len(plan):
        return "writer"

    task = plan[current]
    agent = task.get("agent", "writer")
    return agent


def after_research(state: AgentState) -> str:
    """After research, check if there are more tasks or go to reasoning."""
    plan = state.get("plan", [])
    current = state.get("current_task_index", 0)

    # Check if next task is reasoning
    if current + 1 < len(plan):
        next_task = plan[current + 1]
        if next_task.get("agent") == "reasoning":
            return "reasoning"

    return "writer"


def should_reflect(state: AgentState) -> str:
    """After writer, always go to reflection."""
    return "reflection"


def after_reflection(state: AgentState) -> str:
    """After reflection, decide: revise (loop back to writer) or approve (critic)."""
    threshold = 0.75

    verdict = state.get("reflection_verdict", "APPROVE")
    current_round = state.get("reflection_round", 1)
    score = state.get("reflection_score", {})
    overall = score.get("overall", 0.0)

    if verdict == "APPROVE" or current_round >= 3:
        return "critic"

    if overall >= threshold:
        return "critic"

    return "writer"  # loop back for revision


def after_critic(state: AgentState) -> str:
    """After critic: FAIL → fix → end, PASS → end."""
    verdict = state.get("critic_verdict", "PASS")
    if verdict == "FAIL":
        return "writer_fix"
    return END


def after_writer_fix(state: AgentState) -> str:
    """After writer fix pass, go to end (no more reflection)."""
    return END


# ═══════════════════════════════════════════════════════════════════════════
# Graph Construction
# ═══════════════════════════════════════════════════════════════════════════


def build_langgraph() -> CompiledStateGraph:
    """Build and compile the LangGraph state machine.

    Graph structure:
        START → planner → research → reasoning → writer → reflection
                                                              │
                                        ┌─── REVISE ──────────┘
                                        │    (loop back to writer)
                                        │
                                        └─── APPROVE ──→ critic
                                                          │
                                        ┌─── FAIL ────────┘
                                        │    (writer_fix)
                                        │
                                        └─── PASS ──→ END
    """
    graph = StateGraph(AgentState)

    # ── Add nodes ────────────────────────────────────────────────────────
    graph.add_node("planner", planner_node)
    graph.add_node("writer", writer_node)
    graph.add_node("reflection", reflection_node)
    graph.add_node("critic", critic_node)

    # Writer fix node (for critic failures — simple re-run of writer)
    async def writer_fix_node(state: AgentState) -> dict[str, Any]:
        """One final fix pass after critic failure."""
        fix_instructions = "Fix these critical issues:\n" + "\n".join(
            f"- {i}" for i in state.get("critic_issues", [])
        )
        modified_state = {**state, "improvement_instructions": fix_instructions}
        return await writer_node(modified_state)

    graph.add_node("writer_fix", writer_fix_node)

    # ── Add edges ────────────────────────────────────────────────────────
    # Streamlined: planner → writer → reflection → (loop or) critic → end
    graph.add_edge(START, "planner")
    graph.add_edge("planner", "writer")
    graph.add_edge("writer", "reflection")

    # Conditional: reflection → writer (revise) or critic (approve)
    graph.add_conditional_edges(
        "reflection",
        after_reflection,
        {
            "writer": "writer",
            "critic": "critic",
        },
    )

    # Conditional: critic → writer_fix (fail) or END (pass)
    graph.add_conditional_edges(
        "critic",
        after_critic,
        {
            "writer_fix": "writer_fix",
            END: END,
        },
    )

    graph.add_conditional_edges(
        "writer_fix",
        after_writer_fix,
        {
            END: END,
        },
    )

    # ── Compile ──────────────────────────────────────────────────────────
    compiled = graph.compile()
    logger.info("LangGraph compiled successfully")
    return compiled


# ═══════════════════════════════════════════════════════════════════════════
# Helpers
# ═══════════════════════════════════════════════════════════════════════════


def _extract_json(text: str) -> list[dict[str, Any]] | None:
    """Try to extract a JSON array from LLM output."""
    # Find the first [ and last ]
    start = text.find("[")
    end = text.rfind("]")
    if start != -1 and end != -1 and end > start:
        try:
            return json.loads(text[start : end + 1])
        except json.JSONDecodeError:
            pass
    return None


def _get_current_task_description(state: AgentState, agent_name: str) -> str:
    """Get the task description for the current agent from the plan."""
    plan = state.get("plan", [])
    for task in plan:
        if task.get("agent") == agent_name:
            return task.get("description", state["query"])
    return state["query"]


def _parse_reflection_scores(text: str) -> dict[str, Any]:
    """Parse structured reflection scores from LLM output."""
    import re

    def extract_float(key: str) -> float:
        match = re.search(rf"{key}:\s*([\d.]+)", text, re.IGNORECASE)
        return max(0.0, min(1.0, float(match.group(1)))) if match else 0.5

    score = {
        "completeness": extract_float("COMPLETENESS"),
        "accuracy": extract_float("ACCURACY"),
        "clarity": extract_float("CLARITY"),
        "coherence": extract_float("COHERENCE"),
        "depth": extract_float("DEPTH"),
    }
    score["overall"] = sum(score.values()) / 5

    issues_match = re.search(r"ISSUES?:\s*(.+)", text, re.IGNORECASE)
    if issues_match:
        score["issues"] = [
            i.strip() for i in issues_match.group(1).split(";") if i.strip()
        ]
    else:
        score["issues"] = []

    suggestions_match = re.search(r"SUGGESTIONS?:\s*(.+)", text, re.IGNORECASE)
    if suggestions_match:
        score["suggestions"] = [
            s.strip() for s in suggestions_match.group(1).split(";") if s.strip()
        ]
    else:
        score["suggestions"] = []

    return score
