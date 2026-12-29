"""Chat models: a small Protocol, and a client for any provider with an OpenAI-compatible API."""

from collections.abc import Iterator
from typing import Any, Protocol

from openai import OpenAI
from openai.types.chat import ChatCompletionMessageParam
from pydantic import SecretStr


class ChatModel(Protocol):
    """Anything that turns chat messages into a reply."""

    name: str

    @property
    def params(self) -> dict[str, object]:
        """Generation parameters that change the reply (part of the cache key)."""
        ...

    def complete(self, messages: list[ChatCompletionMessageParam]) -> str:
        """Return the model's reply; raise on failure (never return a fake reply)."""
        ...


class StreamingChatModel(ChatModel, Protocol):
    """A ChatModel that can also return its reply piece by piece as it is generated."""

    def stream(self, messages: list[ChatCompletionMessageParam]) -> Iterator[str]:
        """Yield the reply in pieces; raise on failure, including an empty reply."""
        ...


def usage_tokens(chunk: Any) -> int | None:
    """Total tokens from a stream chunk: OpenAI puts usage on the chunk, Groq in `x_groq`."""
    usage = getattr(chunk, "usage", None)
    if usage is None:
        extra = getattr(chunk, "model_extra", None) or {}
        usage = (extra.get("x_groq") or {}).get("usage")
    if usage is None:
        return None
    total = usage.get("total_tokens") if isinstance(usage, dict) else usage.total_tokens
    return int(total) if total is not None else None


class OpenAICompatible:
    """OpenAI's SDK pointed at any compatible provider through `base_url`."""

    def __init__(
        self,
        base_url: str,
        api_key: SecretStr,
        model: str,
        timeout_s: float = 60.0,
        max_retries: int = 5,
        temperature: float = 0.0,
    ) -> None:
        self.name = model
        self.temperature = temperature
        self.last_tokens: int | None = None
        self._client = OpenAI(
            base_url=base_url,
            api_key=api_key.get_secret_value(),
            timeout=timeout_s,
            max_retries=max_retries,
        )

    @property
    def params(self) -> dict[str, object]:
        return {"temperature": self.temperature}

    def complete(self, messages: list[ChatCompletionMessageParam]) -> str:
        response = self._client.chat.completions.create(
            model=self.name, messages=messages, temperature=self.temperature
        )
        self.last_tokens = response.usage.total_tokens if response.usage else None
        content = response.choices[0].message.content
        if not content:
            raise RuntimeError(f"{self.name} returned an empty reply")
        return content

    def stream(self, messages: list[ChatCompletionMessageParam]) -> Iterator[str]:
        self.last_tokens = None
        chunks = self._client.chat.completions.create(
            model=self.name,
            messages=messages,
            temperature=self.temperature,
            stream=True,
            stream_options={"include_usage": True},  # a last chunk carries the token count
        )
        produced = False
        for chunk in chunks:
            tokens = usage_tokens(chunk)
            if tokens is not None:
                self.last_tokens = tokens
            if chunk.choices and chunk.choices[0].delta.content:
                produced = True
                yield chunk.choices[0].delta.content
        if not produced:
            raise RuntimeError(f"{self.name} returned an empty reply")
