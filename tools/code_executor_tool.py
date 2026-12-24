"""Code executor tool — runs Python code in a sandboxed subprocess."""

from __future__ import annotations

import logging
from typing import Any

from tools.base import BaseTool

logger = logging.getLogger(__name__)

class CodeExecutorTool(BaseTool):
    """Disabled placeholder: a subprocess is not a security sandbox."""

    @property
    def name(self) -> str:
        return "code_executor"

    @property
    def description(self) -> str:
        return "Unavailable: arbitrary Python requires an OS-level sandbox."

    @property
    def schema(self) -> dict[str, Any]:
        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.description,
                "parameters": {
                    "type": "object",
                    "properties": {
                        "code": {
                            "type": "string",
                            "description": "Python code to execute",
                        },
                    },
                    "required": ["code"],
                },
            },
        }

    async def execute(self, *, code: str, **kwargs: Any) -> str:
        logger.warning("Rejected arbitrary code execution request (%d chars)", len(code))
        return "Code execution is disabled. Configure an OS-level sandbox before enabling this tool."
