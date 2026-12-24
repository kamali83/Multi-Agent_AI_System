"""File tool — sandboxed read / write / list operations for agents."""

from __future__ import annotations

import glob as glob_mod
import logging
from pathlib import Path
from typing import Any

from tools.base import BaseTool

logger = logging.getLogger(__name__)

_MAX_READ_SIZE = 10 * 1024 * 1024  # 10 MB
_MAX_WRITE_SIZE = 1 * 1024 * 1024  # 1 MB
_MAX_LIST_RESULTS = 500


class FileTool(BaseTool):
    """Read, write, and list files inside a sandbox directory."""

    def __init__(self, sandbox_dir: str = "./workspace/") -> None:
        self._sandbox = Path(sandbox_dir).resolve()
        self._sandbox.mkdir(parents=True, exist_ok=True)

    # ------------------------------------------------------------------
    # Tool interface
    # ------------------------------------------------------------------

    @property
    def name(self) -> str:
        return "file_manager"

    @property
    def description(self) -> str:
        return "Read, write, and list files within the workspace sandbox."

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
                        "action": {
                            "type": "string",
                            "enum": ["read", "write", "list"],
                            "description": "Operation to perform",
                        },
                        "path": {
                            "type": "string",
                            "description": "File or directory path (relative to workspace)",
                            "default": "",
                        },
                        "content": {
                            "type": "string",
                            "description": "Content to write (only for 'write' action)",
                            "default": "",
                        },
                        "start_line": {
                            "type": "integer",
                            "description": "Start line for read (1-indexed, optional)",
                        },
                        "end_line": {
                            "type": "integer",
                            "description": "End line for read (inclusive, optional)",
                        },
                        "pattern": {
                            "type": "string",
                            "description": "Glob pattern for list action (optional)",
                        },
                    },
                    "required": ["action"],
                },
            },
        }

    async def execute(
        self,
        *,
        action: str,
        path: str = "",
        content: str = "",
        start_line: int | None = None,
        end_line: int | None = None,
        pattern: str | None = None,
        **kwargs: Any,
    ) -> str:
        dispatch = {
            "read": self._read,
            "write": self._write,
            "list": self._list,
        }
        handler = dispatch.get(action)
        if handler is None:
            return f"Unknown action '{action}'. Use: read, write, list"
        return handler(
            path=path,
            content=content,
            start_line=start_line,
            end_line=end_line,
            pattern=pattern,
        )

    # ------------------------------------------------------------------
    # Actions
    # ------------------------------------------------------------------

    def _read(
        self,
        *,
        path: str,
        start_line: int | None = None,
        end_line: int | None = None,
        **kwargs: Any,
    ) -> str:
        resolved = self._resolve(path)
        if isinstance(resolved, str):
            return resolved  # error message

        if not resolved.is_file():
            return f"Not found: {path}"

        if resolved.stat().st_size > _MAX_READ_SIZE:
            return f"File too large ({resolved.stat().st_size} bytes). Max {_MAX_READ_SIZE} bytes."

        text = resolved.read_text(errors="replace")
        lines = text.splitlines(keepends=True)

        if start_line is not None or end_line is not None:
            s = max((start_line or 1) - 1, 0)
            e = end_line or len(lines)
            lines = lines[s:e]
            text = "".join(lines)

        return text

    def _write(self, *, path: str, content: str = "", **kwargs: Any) -> str:
        if len(content.encode("utf-8")) > _MAX_WRITE_SIZE:
            return f"Content too large. Max {_MAX_WRITE_SIZE} bytes."
        resolved = self._resolve(path)
        if isinstance(resolved, str):
            return resolved

        resolved.parent.mkdir(parents=True, exist_ok=True)
        resolved.write_text(content)
        logger.info("Wrote %d bytes to %s", len(content), resolved)
        return f"Written {len(content)} bytes to {path}"

    def _list(
        self, *, path: str = "", pattern: str | None = None, **kwargs: Any
    ) -> str:
        base = self._resolve(path) if path else self._sandbox
        if isinstance(base, str):
            return base

        if not base.is_dir():
            return f"Not a directory: {path or '.'}"

        search = str(base / (pattern or "*"))
        matches = sorted(
            match for match in glob_mod.glob(search)
            if self._is_within_sandbox(Path(match))
        )[:_MAX_LIST_RESULTS]
        if not matches:
            return "No files found."

        rels = [str(Path(m).relative_to(self._sandbox)) for m in matches]
        return "\n".join(rels)

    # ------------------------------------------------------------------
    # Security
    # ------------------------------------------------------------------

    def _resolve(self, path: str) -> Path | str:
        """Resolve *path* inside the sandbox; return error string if invalid."""
        if not path:
            return self._sandbox

        target = (self._sandbox / path).resolve()
        if not self._is_within_sandbox(target):
            return f"Path traversal blocked: '{path}' escapes sandbox"
        return target

    def _is_within_sandbox(self, target: Path) -> bool:
        try:
            target.resolve().relative_to(self._sandbox)
            return True
        except (ValueError, OSError):
            return False
