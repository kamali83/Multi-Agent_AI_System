from .base import BaseAgent, safe_output


class WriterAgent(BaseAgent):
    """
    Converts structured reasoning into final human-readable response.
    """

    async def run(self, input_data: str, *args, **kwargs):
        final_response = f"""
Based on the full multi-agent pipeline analysis:

{input_data}

This response was generated using planner, research, reasoning, tool, and reflection stages.
""".strip()

        return safe_output(final_response)
