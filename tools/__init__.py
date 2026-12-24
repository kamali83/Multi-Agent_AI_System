"""Tool registry — base class and tool exports.

Every tool inherits from ``BaseTool`` and exposes a ``schema`` dict that
conforms to the OpenAI function-calling format.
"""

from __future__ import annotations

from typing import Any

from tools.base import BaseTool
from tools.calculator_tool import CalculatorTool
from tools.code_executor_tool import CodeExecutorTool
from tools.file_tool import FileTool
from tools.search_tool import SearchTool


def get_tools_registry() -> dict[str, BaseTool]:
    """Return a name -> tool instance mapping."""
    tools: list[BaseTool] = [
        SearchTool(),
        CalculatorTool(),
        CodeExecutorTool(),
        FileTool(),
    ]
    return {t.name: t for t in tools}


__all__ = [
    "BaseTool",
    "get_tools_registry",
    "SearchTool",
    "CalculatorTool",
    "CodeExecutorTool",
    "FileTool",
]
