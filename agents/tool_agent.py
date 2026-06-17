from .base import BaseAgent, safe_output


class ToolAgent(BaseAgent):
    """
    Handles tool execution (calculator, search, code execution, etc.)
    """

    async def run(self, input_data: str, *args, **kwargs):
        tool_result = {
            "input": input_data,
            "tools_used": [],
            "result": f"No external tool triggered for: {input_data}"
        }

        return safe_output(tool_result)
