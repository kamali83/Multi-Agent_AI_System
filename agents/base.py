"""Abstract base agent that every specialist agent inherits.

Responsibilities
----------------
* Holds the system prompt that defines the agent's persona.
* Wraps the LLM call (provider-agnostic).
* Tracks conversation history per agent instance.
* Provides a simple tool-call loop (ReAct style).
"""

from __future__ import annotations

import json
import logging
from abc import ABC, abstractmethod
from typing import Any

from config.settings import LLMProvider, Settings, get_settings
from observability.langsmith_tracer import get_tracer

logger = logging.getLogger(__name__)


class BaseAgent(ABC):
    """Thin abstract class — concrete agents override ``system_prompt``
    and ``run``."""

    def __init__(self, name: str, settings: Settings | None = None) -> None:
        self.name = name
        self.settings = settings or get_settings()
        self.history: list[dict[str, str]] = []
        self._client: Any = None  # lazily initialised LLM client

    # ── abstract ─────────────────────────────────────────────────────────
    @property
    @abstractmethod
    def system_prompt(self) -> str:
        """Return the system message that defines this agent's role."""

    @abstractmethod
    async def run(
        self, task: str, context: dict[str, Any] | None = None
    ) -> dict[str, Any]:
        """Execute the agent's core logic and return a result dict."""

    # ── LLM helpers ──────────────────────────────────────────────────────
    def _get_client(self) -> Any:
        """Lazy-init the LLM client based on the configured provider."""
        if self._client is not None:
            return self._client

        if self.settings.llm_provider == LLMProvider.OPENAI:
            from openai import AsyncOpenAI

            self._client = AsyncOpenAI(api_key=self.settings.openai_api_key)
        elif self.settings.llm_provider == LLMProvider.ANTHROPIC:
            from anthropic import AsyncAnthropic

            self._client = AsyncAnthropic(api_key=self.settings.anthropic_api_key)
        elif self.settings.llm_provider == LLMProvider.AZURE:
            from openai import AsyncAzureOpenAI

            self._client = AsyncAzureOpenAI(
                api_key=self.settings.azure_api_key,
                azure_endpoint=self.settings.azure_endpoint,
                api_version="2024-12-01-preview",
            )
        else:
            raise ValueError(f"Unsupported provider: {self.settings.llm_provider}")
        return self._client

    async def call_llm(
        self,
        messages: list[dict[str, str]],
        *,
        temperature: float | None = None,
        max_tokens: int | None = None,
        tools: list[dict] | None = None,
    ) -> Any:
        """Unified async LLM call across providers."""
        client = self._get_client()
        temp = temperature if temperature is not None else self.settings.temperature
        mtok = max_tokens or self.settings.max_tokens

        if self.settings.llm_provider in (LLMProvider.OPENAI, LLMProvider.AZURE):
            kwargs: dict[str, Any] = dict(
                model=(
                    self.settings.openai_model
                    if self.settings.llm_provider == LLMProvider.OPENAI
                    else self.settings.azure_deployment
                ),
                messages=messages,
                temperature=temp,
                max_tokens=mtok,
            )
            if tools:
                kwargs["tools"] = tools
            return await client.chat.completions.create(**kwargs)

        elif self.settings.llm_provider == LLMProvider.ANTHROPIC:
            # Separate system from user messages for Anthropic
            system_msg = ""
            chat_msgs = []
            for m in messages:
                if m["role"] == "system":
                    system_msg = m["content"]
                else:
                    chat_msgs.append(m)
            kwargs = dict(
                model=self.settings.anthropic_model,
                max_tokens=mtok,
                temperature=temp,
                messages=chat_msgs,
            )
            if system_msg:
                kwargs["system"] = system_msg
            return await client.messages.create(**kwargs)

    async def chat(self, user_message: str) -> str:
        """Simple one-turn chat that prepends the system prompt."""
        messages = [
            {"role": "system", "content": self.system_prompt},
            *self.history,
            {"role": "user", "content": user_message},
        ]
        response = await self.call_llm(messages)
        try:
            tracer = get_tracer()
            if tracer.is_enabled:
                tracer.trace_llm_call(
                    model=self.settings.openai_model
                    if self.settings.llm_provider.value == "openai"
                    else self.settings.anthropic_model,
                    messages=messages,
                    response=response,
                    agent_name=self.name,
                )
        except Exception:
            pass
        assistant_text = self._extract_text(response)
        self.history.append({"role": "user", "content": user_message})
        self.history.append({"role": "assistant", "content": assistant_text})
        return assistant_text

    # ── response extraction ──────────────────────────────────────────────
    @staticmethod
    def _extract_text(response: Any) -> str:
        """Pull the text content from either OpenAI or Anthropic responses."""
        if hasattr(response, "choices"):  # OpenAI / Azure
            return response.choices[0].message.content or ""
        if hasattr(response, "content"):  # Anthropic
            parts = []
            for block in response.content:
                if hasattr(block, "text"):
                    parts.append(block.text)
            return "\n".join(parts)
        return str(response)

    # ── ReAct loop helper ────────────────────────────────────────────────
    async def react_loop(
        self,
        task: str,
        tools_registry: dict[str, Any],
        max_steps: int | None = None,
    ) -> str:
        """Simple ReAct (Reason + Act) loop.

        The LLM decides whether to call a tool or return a final answer.
        """
        steps = max_steps or self.settings.max_agent_iterations
        tool_schemas = [t.schema for t in tools_registry.values()]

        messages: list[dict[str, str]] = [
            {"role": "system", "content": self.system_prompt},
            {"role": "user", "content": task},
        ]

        for _ in range(steps):
            response = await self.call_llm(messages, tools=tool_schemas)
            try:
                tracer = get_tracer()
                if tracer.is_enabled:
                    tracer.trace_llm_call(
                        model=self.settings.openai_model
                        if self.settings.llm_provider.value == "openai"
                        else self.settings.anthropic_model,
                        messages=messages,
                        response=response,
                        agent_name=self.name,
                    )
            except Exception:
                pass
            choice = response.choices[0]

            # If the model wants to call a tool
            if choice.message.tool_calls:
                messages.append(choice.message)
                for tc in choice.message.tool_calls:
                    fn_name = tc.function.name
                    fn_args = json.loads(tc.function.arguments)
                    logger.info(
                        "Agent %s calling tool %s with %s", self.name, fn_name, fn_args
                    )
                    tool_fn = tools_registry.get(fn_name)
                    result = (
                        await tool_fn.execute(**fn_args)
                        if tool_fn
                        else f"Tool {fn_name} not found"
                    )
                    messages.append(
                        {
                            "role": "tool",
                            "tool_call_id": tc.id,
                            "content": str(result),
                        }
                    )
            else:
                return choice.message.content or ""

        return "Max iterations reached without a final answer."

    def reset(self) -> None:
        """Clear conversation history."""
        self.history.clear()

    def __repr__(self) -> str:
        return f"<{self.__class__.__name__} name={self.name!r}>"
