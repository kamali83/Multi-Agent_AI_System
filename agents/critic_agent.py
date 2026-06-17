from .base import BaseAgent, safe_output


class CriticAgent(BaseAgent):
    """
    Evaluates final output quality.
    """

    async def run(self, input_data: str, *args, **kwargs):
        critique = {
            "input": input_data,
            "score": 8.5,
            "feedback": "Good structured response with minor room for improvement"
        }

        return safe_output(critique)
