from typing import TypedDict, Optional, Dict, Any
from langgraph.graph import StateGraph, END


# =========================
# 1. STATE DEFINITION
# =========================
class AgentState(TypedDict):
    input: str
    plan: dict | None
    research: dict | None
    reasoning: dict | None
    tool_result: dict | None
    reflection: dict | None
    final: str | None


# =========================
# 2. GRAPH BUILDER CLASS
# =========================
class LangGraphCoordinator:

    def __init__(self, planner, research, reasoning, tool, reflection, writer):
        self.planner = planner
        self.research = research
        self.reasoning = reasoning
        self.tool = tool
        self.reflection = reflection
        self.writer = writer

        self.graph = self._build_graph()

    # =========================
    # NODE FUNCTIONS
    # =========================

    async def plan_node(self, state: AgentState):
        result = await self.planner.run(state["input"])
        state["plan"] = result["output"]
        return state

    async def research_node(self, state: AgentState):
        plan_dict = state["plan"] or {}
        query_str = plan_dict.get("goal", state["input"]) if isinstance(plan_dict, dict) else state["input"]
        result = await self.research.run(query_str)
        state["research"] = result["output"]
        return state

    async def reasoning_node(self, state: AgentState):
        research_dict = state["research"] or {}
        research_str = research_dict.get("summary", "") if isinstance(research_dict, dict) else str(research_dict)
        result = await self.reasoning.run(research_str)
        state["reasoning"] = result["output"]
        return state

    async def tool_node(self, state: AgentState):
        reasoning_dict = state["reasoning"] or {}
        reasoning_str = reasoning_dict.get("conclusion", "") if isinstance(reasoning_dict, dict) else str(reasoning_dict)
        result = await self.tool.run(reasoning_str)
        state["tool_result"] = result["output"]
        return state

    async def reflection_node(self, state: AgentState):
        if state.get("tool_result"):
            tool_dict = state["tool_result"] or {}
            input_str = tool_dict.get("result", "") if isinstance(tool_dict, dict) else str(tool_dict)
        else:
            reasoning_dict = state["reasoning"] or {}
            input_str = reasoning_dict.get("conclusion", "") if isinstance(reasoning_dict, dict) else str(reasoning_dict)
        result = await self.reflection.run(input_str)
        state["reflection"] = result["output"]
        return state

    async def writer_node(self, state: AgentState):
        research_dict = state["research"] or {}
        research_str = research_dict.get("summary", "") if isinstance(research_dict, dict) else ""

        reasoning_dict = state["reasoning"] or {}
        reasoning_str = reasoning_dict.get("analysis", "") if isinstance(reasoning_dict, dict) else ""

        tool_dict = state["tool_result"] or {}
        tool_str = tool_dict.get("result", "") if isinstance(tool_dict, dict) else ""

        reflection_dict = state["reflection"] or {}
        reflection_str = reflection_dict.get("evaluation", "") if isinstance(reflection_dict, dict) else ""

        context_parts = [
            f"Goal: {state['input']}",
            f"Research Findings: {research_str}" if research_str else None,
            f"Analysis: {reasoning_str}" if reasoning_str else None,
            f"Tool Execution: {tool_str}" if tool_str else None,
            f"Reflection Evaluation: {reflection_str}" if reflection_str else None
        ]
        writer_input = "\n\n".join(part for part in context_parts if part)

        result = await self.writer.run(writer_input)
        state["final"] = result["output"]
        return state

    # =========================
    # CONDITIONAL ROUTING
    # =========================
    def should_use_tool(self, state: AgentState) -> str:
        query = state["input"].lower()
        math_keywords = ["calc", "calculator", "math", "+", "-", "*", "/", "solve", "compute", "sum", "average"]
        if any(keyword in query for keyword in math_keywords):
            return "tool"
        return "reflection"

    # =========================
    # GRAPH DEFINITION
    # =========================
    def _build_graph(self):
        graph = StateGraph(AgentState)

        graph.add_node("planner", self.plan_node)
        graph.add_node("research", self.research_node)
        graph.add_node("reasoning", self.reasoning_node)
        graph.add_node("tool", self.tool_node)
        graph.add_node("reflection", self.reflection_node)
        graph.add_node("writer", self.writer_node)

        graph.set_entry_point("planner")

        graph.add_edge("planner", "research")
        graph.add_edge("research", "reasoning")

        # Conditional branching from reasoning to tool or reflection
        graph.add_conditional_edges(
            "reasoning",
            self.should_use_tool,
            {
                "tool": "tool",
                "reflection": "reflection"
            }
        )

        graph.add_edge("tool", "reflection")
        graph.add_edge("reflection", "writer")
        graph.add_edge("writer", END)

        return graph.compile()

    # =========================
    # PUBLIC RUN METHOD
    # =========================
    async def run(self, input_text: str):
        initial_state: AgentState = {
            "input": input_text,
            "plan": None,
            "research": None,
            "reasoning": None,
            "tool_result": None,
            "reflection": None,
            "final": None,
        }

        result = await self.graph.ainvoke(initial_state)

        return {
            "plan": result.get("plan"),
            "response": result.get("final"),
        }
