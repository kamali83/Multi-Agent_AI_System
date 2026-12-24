import traceback


class AgentCoordinator:
    def __init__(self, planner, research, reasoning, tool, reflection, writer):
        self.planner = planner
        self.research = research
        self.reasoning = reasoning
        self.tool = tool
        self.reflection = reflection
        self.writer = writer

    async def run(self, input_data: str, session_id: str = "default"):
        try:
            # 1. Planning
            plan = await self.planner.run(input_data)
            plan = plan.get("output")

            # 2. Research — extract goal string from plan dict
            plan_query = plan.get("goal", input_data) if isinstance(plan, dict) else str(plan)
            research = await self.research.run(plan_query)
            research = research.get("output")

            # 3. Reasoning
            reasoning = await self.reasoning.run(research)
            reasoning = reasoning.get("output")

            # 4. Tool use
            tool_result = await self.tool.run(reasoning)
            tool_result = tool_result.get("output")

            # 5. Reflection
            reflection = await self.reflection.run(tool_result)
            reflection = reflection.get("output")

            # 6. Final writing
            final = await self.writer.run(reflection)
            final = final.get("output")

            return {
                "plan": plan,
                "response": final,
                "error": None
            }

        except Exception as e:
            return {
                "plan": None,
                "response": "Error during execution",
                "error": str(e),
                "traceback": traceback.format_exc()
            }
