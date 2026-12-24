"""Calculator tool — safe mathematical expression evaluation."""

from __future__ import annotations

import ast
import logging
import math
import operator
import re
from typing import Any

from tools.base import BaseTool

_ARITHMETIC_EXPRESSION = re.compile(
    r"(?<![\w.])[+-]?\d+(?:\.\d+)?(?:\s*(?:\*\*|[+\-*/%])\s*\d+(?:\.\d+)?)+"
)


def extract_arithmetic_expression(query: str) -> str | None:
    """Return the first bounded arithmetic expression embedded in a query."""
    match = _ARITHMETIC_EXPRESSION.search(query)
    return match.group(0) if match else None

logger = logging.getLogger(__name__)


class CalculatorTool(BaseTool):
    """Evaluates mathematical expressions safely (no exec/eval on raw input)."""

    # Allowed operators
    _OPS: dict[type, Any] = {
        ast.Add: operator.add,
        ast.Sub: operator.sub,
        ast.Mult: operator.mul,
        ast.Div: operator.truediv,
        ast.Pow: operator.pow,
        ast.USub: operator.neg,
        ast.Mod: operator.mod,
    }

    @property
    def name(self) -> str:
        return "calculator"

    @property
    def description(self) -> str:
        return "Evaluate a mathematical expression and return the result."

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
                        "expression": {
                            "type": "string",
                            "description": "Mathematical expression to evaluate, e.g. '2 + 3 * 4'",
                        }
                    },
                    "required": ["expression"],
                },
            },
        }

    async def execute(self, *, expression: str, **kwargs: Any) -> str:
        """Safely evaluate a math expression."""
        if len(expression) > 256:
            return "Error: expression is too long (maximum 256 characters)."
        logger.info("CalculatorTool evaluating: %s", expression)
        try:
            result = self._safe_eval(expression)
            return f"{expression} = {result}"
        except Exception as exc:
            return f"Error evaluating '{expression}': {exc}"

    def _safe_eval(self, expr: str) -> float:
        """Parse and evaluate using AST — no arbitrary code execution."""
        tree = ast.parse(expr, mode="eval")
        if sum(1 for _ in ast.walk(tree)) > 64:
            raise ValueError("Expression is too complex")
        return self._eval_node(tree.body)

    def _eval_node(self, node: ast.AST) -> float:
        if isinstance(node, ast.Constant) and type(node.value) in (int, float):
            return self._bounded(float(node.value))
        if isinstance(node, ast.BinOp):
            left = self._eval_node(node.left)
            right = self._eval_node(node.right)
            op = self._OPS.get(type(node.op))
            if op is None:
                raise ValueError(f"Unsupported operator: {type(node.op).__name__}")
            if isinstance(node.op, ast.Pow) and abs(right) > 100:
                raise ValueError("Exponent magnitude is limited to 100")
            return self._bounded(op(left, right))
        if isinstance(node, ast.UnaryOp):
            operand = self._eval_node(node.operand)
            op = self._OPS.get(type(node.op))
            if op is None:
                raise ValueError(
                    f"Unsupported unary operator: {type(node.op).__name__}"
                )
            return self._bounded(op(operand))
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
            fn_name = node.func.id
            allowed_fns = {
                "sqrt": math.sqrt,
                "log": math.log,
                "sin": math.sin,
                "cos": math.cos,
                "tan": math.tan,
                "abs": abs,
                "round": round,
            }
            if fn_name in allowed_fns:
                args = [self._eval_node(a) for a in node.args]
                return self._bounded(float(allowed_fns[fn_name](*args)))
            raise ValueError(f"Function '{fn_name}' is not allowed")
        raise ValueError(f"Unsupported expression: {ast.dump(node)}")

    @staticmethod
    def _bounded(value: float) -> float:
        if not math.isfinite(value) or abs(value) > 1e100:
            raise ValueError("Result is outside the supported numeric range")
        return value
