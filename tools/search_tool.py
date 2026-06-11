"""Web search tool — wraps a search API for agent use."""

from __future__ import annotations

import logging
import os
from typing import Any

from tavily import TavilyClient

from config.settings import get_settings

logger = logging.getLogger(__name__)


class SearchTool:
    """Searches the web using an external search API."""

    @property
    def name(self) -> str:
        return "web_search"

    @property
    def description(self) -> str:
        return "Search the web for information on a given query."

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
                        "query": {
                            "type": "string",
                            "description": "The search query",
                        },
                        "num_results": {
                            "type": "integer",
                            "description": "Number of results to return (default 5)",
                            "default": 5,
                        },
                    },
                    "required": ["query"],
                },
            },
        }

    async def execute(self, *, query: str, num_results: int = 5, **kwargs: Any) -> str:
        """Run a web search via Tavily and return formatted results."""
        settings = get_settings()
        api_key = settings.tavily_api_key or os.getenv("TAVILY_API_KEY")
        if not api_key:
            return "Search unavailable: TAVILY_API_KEY not configured"

        logger.info("SearchTool query=%r num_results=%d", query, num_results)
        try:
            client = TavilyClient(api_key=api_key)
            response = client.search(query, max_results=num_results)
            results = response.get("results", [])
            return self._format_results(results)
        except Exception as exc:
            logger.error("SearchTool failed: %s", exc)
            return f"Search error: {exc}"

    @staticmethod
    def _format_results(results: list[dict[str, Any]]) -> str:
        lines = []
        for r in results:
            lines.append(f"- **{r['title']}**\n  {r['url']}\n  {r['snippet']}")
        return "\n".join(lines) if lines else "No results found."
