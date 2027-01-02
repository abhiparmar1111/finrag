"""Disk cache for LLM replies: the same model, messages and parameters never cost a second call."""

import hashlib
import json
from collections.abc import Iterator
from datetime import UTC, datetime
from pathlib import Path

from openai.types.chat import ChatCompletionMessageParam

from finrag.generation.llm import ChatModel


def cache_key(
    model: str, messages: list[ChatCompletionMessageParam], params: dict[str, object]
) -> str:
    """SHA-256 of the canonical JSON of everything that changes the reply."""
    payload = json.dumps(
        {"model": model, "messages": messages, "params": params},
        sort_keys=True,
        ensure_ascii=False,
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


class DiskCache:
    """One JSON file per reply, in 256 subfolders named by the key's first two characters."""

    def __init__(self, directory: Path) -> None:
        self.directory = directory

    def _path(self, key: str) -> Path:
        return self.directory / key[:2] / f"{key}.json"

    def get(self, key: str) -> str | None:
        """The cached reply, or None if this key was never stored."""
        path = self._path(key)
        if not path.exists():
            return None
        record = json.loads(path.read_text(encoding="utf-8"))
        return str(record["reply"])

    def put(self, key: str, model: str, reply: str) -> None:
        """Store a reply atomically: write a temporary file, then rename it into place."""
        path = self._path(key)
        path.parent.mkdir(parents=True, exist_ok=True)
        record = {
            "model": model,
            "reply": reply,
            "created_at": datetime.now(UTC).isoformat(),
        }
        part = path.with_suffix(".json.part")
        part.write_text(json.dumps(record, ensure_ascii=False), encoding="utf-8")
        part.replace(path)


class CachedModel:
    """A ChatModel that answers from the cache when it can and stores every new reply."""

    def __init__(self, inner: ChatModel, cache: DiskCache) -> None:
        self.inner = inner
        self.cache = cache
        self.name = inner.name
        self.last_hit = False  # for display only: was the last reply served from the cache?

    @property
    def params(self) -> dict[str, object]:
        return self.inner.params

    @property
    def last_wait_s(self) -> float:
        """Seconds the last call waited for a rate limiter inside; zero on a cache hit."""
        return 0.0 if self.last_hit else float(getattr(self.inner, "last_wait_s", 0.0))

    def complete(self, messages: list[ChatCompletionMessageParam]) -> str:
        key = cache_key(self.name, messages, self.params)
        cached = self.cache.get(key)
        self.last_hit = cached is not None
        if cached is not None:
            return cached
        reply = self.inner.complete(messages)  # an exception here means nothing is stored
        self.cache.put(key, self.name, reply)
        return reply

    def stream(self, messages: list[ChatCompletionMessageParam]) -> Iterator[str]:
        """A cached reply comes back as one piece; a new one streams and is stored only once
        it is complete, so a failure or a client that stops reading never caches a fragment."""
        key = cache_key(self.name, messages, self.params)
        cached = self.cache.get(key)
        self.last_hit = cached is not None
        if cached is not None:
            yield cached
            return
        inner_stream = getattr(self.inner, "stream", None)
        if inner_stream is None:
            raise TypeError(f"{type(self.inner).__name__} cannot stream")
        parts: list[str] = []
        for part in inner_stream(messages):
            parts.append(part)
            yield part
        self.cache.put(key, self.name, "".join(parts))
