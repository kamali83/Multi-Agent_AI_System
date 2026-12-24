"""Web search tool — wraps a search API for agent use."""

from __future__ import annotations

import asyncio
import logging
import os
from typing import Any

from tavily import TavilyClient

from config.settings import get_settings
from tools.base import BaseTool

logger = logging.getLogger(__name__)


class SearchTool(BaseTool):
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
        query = query.strip()
        if not query or len(query) > 2_000:
            return "Search unavailable: query must contain 1 to 2000 characters."
        if not 1 <= num_results <= 10:
            return "Search unavailable: num_results must be between 1 and 10."
        settings = get_settings()
        api_key = settings.tavily_api_key or os.getenv("TAVILY_API_KEY")
        if not api_key:
            return "Search unavailable: TAVILY_API_KEY not configured"

        logger.info("SearchTool query_chars=%d num_results=%d", len(query), num_results)
        try:
            client = TavilyClient(api_key=api_key)
            response = await asyncio.to_thread(
                client.search, query, max_results=num_results
            )
            results = response.get("results", [])
            return self._format_results(results)
        except Exception:
            logger.exception("SearchTool failed")
            return "Search unavailable: the provider request failed."

    @staticmethod
    def _format_results(results: list[dict[str, Any]]) -> str:
        lines = []
        for r in results[:10]:
            title = str(r.get("title", "Untitled"))[:300]
            url = str(r.get("url", ""))[:2_000]
            snippet = str(r.get("snippet", ""))[:1_500]
            lines.append(f"- **{title}**\n  {url}\n  {snippet}")
        return "\n".join(lines) if lines else "No results found."
