"""LLM provider abstraction decoupling ChatService from a specific SDK."""

from __future__ import annotations

import logging
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Any, Protocol

import httpx
from openai import APIError, AsyncOpenAI

logger = logging.getLogger(__name__)

TextDeltaCallback = Callable[[str], Awaitable[None]]


class LLMGatewayError(RuntimeError):
    """Raised when the upstream LLM provider fails or returns a non-completed response."""


@dataclass(frozen=True)
class LLMUsage:
    input_tokens: int = 0
    output_tokens: int = 0
    cached_tokens: int = 0


@dataclass(frozen=True)
class LLMCompletion:
    """Normalized provider response returned by an LLMGateway."""

    output: list[Any]
    output_text: str
    usage: LLMUsage = LLMUsage()
    response_id: str | None = None


class LLMGateway(Protocol):
    async def complete(
        self,
        *,
        model: str,
        instructions: str,
        input_items: list[dict[str, Any]],
        tools: list[dict[str, Any]],
        text_format: dict[str, Any],
        tool_choice: str = "auto",
        on_text_delta: TextDeltaCallback | None = None,
    ) -> LLMCompletion: ...


def extract_usage(response: Any) -> LLMUsage:
    usage = getattr(response, "usage", None)
    if usage is None:
        return LLMUsage()
    input_tokens = int(getattr(usage, "input_tokens", 0) or 0)
    output_tokens = int(getattr(usage, "output_tokens", 0) or 0)
    details = getattr(usage, "input_tokens_details", None)
    cached_tokens = int(getattr(details, "cached_tokens", 0) or 0) if details else 0
    return LLMUsage(
        input_tokens=input_tokens,
        output_tokens=output_tokens,
        cached_tokens=cached_tokens,
    )


class OpenAIResponsesGateway:
    """LLMGateway backed by OpenAI Responses API streaming."""

    def __init__(self, client: AsyncOpenAI | Any):
        self._client = client

    async def complete(
        self,
        *,
        model: str,
        instructions: str,
        input_items: list[dict[str, Any]],
        tools: list[dict[str, Any]],
        text_format: dict[str, Any],
        tool_choice: str = "auto",
        on_text_delta: TextDeltaCallback | None = None,
    ) -> LLMCompletion:
        # Consume upstream SSE directly to avoid gateway non-stream aggregation placeholders.
        try:
            async with self._client.responses.stream(
                model=model,
                instructions=instructions,
                input=input_items,
                tools=tools,
                text=text_format,
                tool_choice=tool_choice,
            ) as stream:
                if on_text_delta is not None and hasattr(stream, "__aiter__"):
                    async for event in stream:
                        if getattr(event, "type", None) == "response.output_text.delta":
                            delta = getattr(event, "delta", "")
                            if isinstance(delta, str) and delta:
                                await on_text_delta(delta)
                response = await stream.get_final_response()
        except (APIError, httpx.HTTPError, RuntimeError) as exc:
            logger.warning("LLM upstream call failed: %s", type(exc).__name__)
            raise LLMGatewayError("The assistant response did not complete") from exc

        if getattr(response, "status", None) != "completed":
            logger.warning(
                "LLM response ended with non-completed status=%s",
                getattr(response, "status", None),
            )
            raise LLMGatewayError("The assistant response did not complete")

        return LLMCompletion(
            output=list(getattr(response, "output", []) or []),
            output_text=str(getattr(response, "output_text", "") or ""),
            usage=extract_usage(response),
            response_id=getattr(response, "id", None),
        )
