from .base import BaseAgent, safe_output


class PlannerAgent(BaseAgent):
    """
    Converts user input into structured execution plan.
    """

    async def run(self, input_data: str, *args, **kwargs):
        plan = {
            "goal": input_data,
            "steps": [
                "analyze_request",
                "gather_information",
                "reason",
                "use_tools_if_needed",
                "generate_response"
            ]
        }

        return safe_output(plan)
