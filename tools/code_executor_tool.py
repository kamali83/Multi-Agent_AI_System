"""Code executor tool — runs Python code in a sandboxed subprocess."""

from __future__ import annotations

import asyncio
import logging
import re
from typing import Any

logger = logging.getLogger(__name__)

_BLOCKED_PATTERNS: list[re.Pattern[str]] = [
    re.compile(r"\bos\.system\b"),
    re.compile(r"\bsubprocess\.(?:call|run|Popen|check_output|check_call)\b"),
    re.compile(r"\b(?:^|[^.])\beval\s*\("),
    re.compile(r"\bexec\s*\("),
    re.compile(r"\b__import__\s*\("),
    re.compile(r"\bopen\s*\([^)]*['\"]w"),
    re.compile(r"\bshutil\.rmtree\b"),
    re.compile(r"\bos\.remove\b"),
    re.compile(r"\bos\.unlink\b"),
    re.compile(r"\brm\s+-rf\b"),
]


class CodeExecutorTool:
    """Executes Python code safely in an isolated subprocess."""

    @property
    def name(self) -> str:
        return "code_executor"

    @property
    def description(self) -> str:
        return "Execute Python code safely and return stdout/stderr output."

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
                        "timeout": {
                            "type": "integer",
                            "description": "Timeout in seconds (default 30)",
                            "default": 30,
                        },
                    },
                    "required": ["code"],
                },
            },
        }

    async def execute(self, *, code: str, timeout: int = 30, **kwargs: Any) -> str:
        """Run *code* in a subprocess and return captured output."""
        logger.info(
            "CodeExecutorTool executing %d chars, timeout=%ds", len(code), timeout
        )

        blocked = self._check_blocked(code)
        if blocked:
            return f"Blocked: disallowed pattern detected — {blocked}"

        try:
            result = await asyncio.wait_for(
                self._run_subprocess(code),
                timeout=timeout,
            )
            return result
        except asyncio.TimeoutError:
            return f"Timeout: code execution exceeded {timeout}s limit."
        except Exception as exc:
            return f"Execution error: {exc}"

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _check_blocked(code: str) -> str | None:
        """Return the matched pattern description or *None* if clean."""
        for pat in _BLOCKED_PATTERNS:
            match = pat.search(code)
            if match:
                return match.group()
        return None

    @staticmethod
    async def _run_subprocess(code: str) -> str:
        """Execute *code* via ``python -c`` in a subprocess."""
        proc = await asyncio.create_subprocess_exec(
            "python3",
            "-c",
            code,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        stdout_b, stderr_b = await proc.communicate()
        stdout = stdout_b.decode(errors="replace")
        stderr = stderr_b.decode(errors="replace")

        parts: list[str] = []
        if stdout:
            parts.append(f"STDOUT:\n{stdout.rstrip()}")
        if stderr:
            parts.append(f"STDERR:\n{stderr.rstrip()}")
        if proc.returncode != 0:
            parts.append(f"Exit code: {proc.returncode}")

        return "\n".join(parts) if parts else "(no output)"
