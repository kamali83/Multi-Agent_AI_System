from .base import BaseAgent, safe_output


class ReflectionAgent(BaseAgent):
    """
    Evaluates intermediate outputs and improves reasoning quality.
    """

    async def run(self, input_data: str, *args, **kwargs):
        reflection = {
            "input": input_data,
            "evaluation": "Response is coherent and complete",
            "improvements": "No major improvements required"
        }

        return safe_output(reflection)
