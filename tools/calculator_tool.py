"""Calculator tool — safe mathematical expression evaluation."""

from __future__ import annotations

import ast
import logging
import math
import operator
from typing import Any

logger = logging.getLogger(__name__)


class CalculatorTool:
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
        logger.info("CalculatorTool evaluating: %s", expression)
        try:
            result = self._safe_eval(expression)
            return f"{expression} = {result}"
        except Exception as exc:
            return f"Error evaluating '{expression}': {exc}"

    def _safe_eval(self, expr: str) -> float:
        """Parse and evaluate using AST — no arbitrary code execution."""
        tree = ast.parse(expr, mode="eval")
        return self._eval_node(tree.body)

    def _eval_node(self, node: ast.AST) -> float:
        if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
            return float(node.value)
        if isinstance(node, ast.BinOp):
            left = self._eval_node(node.left)
            right = self._eval_node(node.right)
            op = self._OPS.get(type(node.op))
            if op is None:
                raise ValueError(f"Unsupported operator: {type(node.op).__name__}")
            return op(left, right)
        if isinstance(node, ast.UnaryOp):
            operand = self._eval_node(node.operand)
            op = self._OPS.get(type(node.op))
            if op is None:
                raise ValueError(
                    f"Unsupported unary operator: {type(node.op).__name__}"
                )
            return op(operand)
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
                return float(allowed_fns[fn_name](*args))
            raise ValueError(f"Function '{fn_name}' is not allowed")
        raise ValueError(f"Unsupported expression: {ast.dump(node)}")
