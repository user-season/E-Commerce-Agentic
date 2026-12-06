"""LLM provider abstraction with transient retry/backoff and optional fallback model."""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Any, Protocol

import httpx
from openai import APIConnectionError, APIError, APIStatusError, AsyncOpenAI, RateLimitError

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


def _is_retryable(exc: Exception) -> bool:
    if isinstance(exc, (RateLimitError, APIConnectionError, httpx.TimeoutException, httpx.NetworkError)):
        return True
    if isinstance(exc, APIStatusError):
        return exc.status_code == 429 or exc.status_code >= 500
    return False


class OpenAIResponsesGateway:
    """LLMGateway backed by OpenAI Responses API streaming with retry and fallback model."""

    def __init__(
        self,
        client: AsyncOpenAI | Any,
        *,
        max_retries: int = 2,
        fallback_model: str | None = "",
        base_backoff_seconds: float = 0.5,
    ):
        self._client = client
        self._max_retries = max(0, max_retries)
        self._fallback_model = (fallback_model or "").strip()
        self._base_backoff_seconds = max(0.0, base_backoff_seconds)

    async def _call_once(
        self,
        *,
        model: str,
        instructions: str,
        input_items: list[dict[str, Any]],
        tools: list[dict[str, Any]],
        text_format: dict[str, Any],
        tool_choice: str,
        on_text_delta: TextDeltaCallback | None,
    ) -> LLMCompletion:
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
        models_to_try = [model]
        if self._fallback_model and self._fallback_model != model:
            models_to_try.append(self._fallback_model)

        last_exc: Exception | None = None
        for current_model in models_to_try:
            for attempt in range(self._max_retries + 1):
                emitted_delta = False

                async def _tracked_delta(text: str) -> None:
                    nonlocal emitted_delta
                    emitted_delta = True
                    if on_text_delta is not None:
                        await on_text_delta(text)

                delta_cb = _tracked_delta if on_text_delta is not None else None
                try:
                    return await self._call_once(
                        model=current_model,
                        instructions=instructions,
                        input_items=input_items,
                        tools=tools,
                        text_format=text_format,
                        tool_choice=tool_choice,
                        on_text_delta=delta_cb,
                    )
                except (APIError, httpx.HTTPError, RuntimeError, LLMGatewayError) as exc:
                    last_exc = exc
                    logger.warning(
                        "LLM call failed (model=%s, attempt=%d/%d): %s",
                        current_model,
                        attempt + 1,
                        self._max_retries + 1,
                        type(exc).__name__,
                    )
                    # Never retry after partial text has already been streamed to the client.
                    if emitted_delta:
                        raise LLMGatewayError("The assistant response did not complete") from exc
                    if attempt < self._max_retries and _is_retryable(exc):
                        await asyncio.sleep(self._base_backoff_seconds * (2**attempt))
                        continue
                    break

        raise LLMGatewayError("The assistant response did not complete") from last_exc
