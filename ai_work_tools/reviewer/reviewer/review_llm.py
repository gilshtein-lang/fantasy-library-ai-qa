"""Model access for the reviewer: one small interface and one real client.

The agent loop talks to `LLMClient`, never to the SDK directly, so a test can pass a fake client
that returns scripted answers (no API key, no network). `AnthropicClient` is the real one; it
uses the Messages API with tool use.

Not run: this file was written without an API key and has not been executed.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Any, Protocol


@dataclass
class LLMResponse:
    """One model answer, reduced to plain data.

    content: a list of {"type": "text", "text": ...} and
             {"type": "tool_use", "id": ..., "name": ..., "input": {...}} blocks.
    stop_reason: "end_turn", "tool_use", "max_tokens", ...
    """

    content: list[dict[str, Any]]
    stop_reason: str
    input_tokens: int
    output_tokens: int


class LLMClient(Protocol):
    def create(
        self,
        *,
        system: str,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]],
        max_tokens: int,
    ) -> LLMResponse: ...


class AnthropicClient:
    """The Anthropic Messages API. Needs the `anthropic` package and ANTHROPIC_API_KEY."""

    def __init__(self, model: str) -> None:
        try:
            import anthropic
        except ImportError as error:
            raise RuntimeError("the 'anthropic' package is not installed: pip install anthropic") from error
        if not os.environ.get("ANTHROPIC_API_KEY"):
            raise RuntimeError("ANTHROPIC_API_KEY is not set")
        self._client = anthropic.Anthropic()
        self._model = model

    def create(
        self,
        *,
        system: str,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]],
        max_tokens: int,
    ) -> LLMResponse:
        response = self._client.messages.create(
            model=self._model,
            max_tokens=max_tokens,
            system=system,
            tools=tools,
            messages=messages,
        )
        content: list[dict[str, Any]] = []
        for block in response.content:
            if block.type == "text":
                content.append({"type": "text", "text": block.text})
            elif block.type == "tool_use":
                content.append(
                    {"type": "tool_use", "id": block.id, "name": block.name, "input": dict(block.input)}
                )
            # Other block types are not used by this agent and are dropped.
        return LLMResponse(
            content=content,
            stop_reason=response.stop_reason or "",
            input_tokens=response.usage.input_tokens,
            output_tokens=response.usage.output_tokens,
        )
