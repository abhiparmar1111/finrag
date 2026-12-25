"""Chat models: a small Protocol, and a client for any provider with an OpenAI-compatible API."""

from typing import Protocol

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
        self._client = OpenAI(
            base_url=base_url,
            api_key=api_key.get_secret_value(),
            timeout=timeout_s,
            max_retries=max_retries,
        )
        self.last_tokens: int | None = None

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
