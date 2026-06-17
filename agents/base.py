class BaseAgent:
    """
    Base class for all agents.
    Ensures consistent async interface.
    """

    async def run(self, input_data: str, *args, **kwargs):
        raise NotImplementedError("Each agent must implement run()")


def safe_output(value):
    """
    Standard wrapper to enforce unified agent output format.
    """
    return {"output": value}
