"""Shared fakes for the API and MCP tests: a retriever, a chat model and Services.

On the test path through `pythonpath = ["tests"]` in pyproject.toml.
"""

from collections.abc import Iterator
from dataclasses import dataclass, field

import httpx
import openai
from openai.types.chat import ChatCompletionMessageParam

from finrag.api.services import Services
from finrag.retrieval.pipeline import RetrievalConfig, RetrievalResult
from finrag.schemas import Chunk, SearchHit

DOC = "MICROSOFT_2016_10K"
CONFIG = RetrievalConfig("dense_rerank", bm25=False, dense=True, rerank=True)
REPLY = ["Total cost of revenue was ", "$32,780 million 【1†L4-L6】", " [9]."]


def hit(page: int, text: str, kind: str = "table", score: float = 0.9) -> SearchHit:
    chunk = Chunk(
        chunk_id=f"c{page}",
        doc_name=DOC,
        company="Microsoft",
        page=page,
        kind=kind,
        text=text,
        n_tokens=10,
    )
    return SearchHit(chunk=chunk, score=score)


class FakeRetriever:
    def __init__(self) -> None:
        self.doc_names: list[str | None] = []

    def search(
        self, question: str, config: RetrievalConfig, doc_name: str | None = None
    ) -> RetrievalResult:
        self.doc_names.append(doc_name)
        hits = [hit(51, "| Total cost of revenue | 32,780 |"), hit(16, "x" * 900, "text", 0.5)]
        return RetrievalResult(hits=hits, candidates=hits, timings_ms={"total": 12.0})


class FakeModel:
    name = "fake-model"

    def __init__(self, pieces: list[str], error: Exception | None = None) -> None:
        self.pieces = pieces
        self.error = error
        self.last_hit = False
        self.last_wait_s = 0.0
        self.messages: list[ChatCompletionMessageParam] = []

    @property
    def params(self) -> dict[str, object]:
        return {}

    def complete(self, messages: list[ChatCompletionMessageParam]) -> str:
        self.messages = messages
        if self.error:
            raise self.error
        return "".join(self.pieces)

    def stream(self, messages: list[ChatCompletionMessageParam]) -> Iterator[str]:
        self.messages = messages
        for i, piece in enumerate(self.pieces):
            if self.error and i == 1:
                raise self.error
            yield piece


@dataclass
class State:
    closed: int = 0
    points: list[int | Exception] = field(default_factory=lambda: [39115])
    retriever: FakeRetriever = field(default_factory=FakeRetriever)
    model: FakeModel = field(default_factory=lambda: FakeModel(REPLY))


def fake_services(state: State) -> Services:
    def count() -> int:
        value = state.points[0]
        if isinstance(value, Exception):
            raise value
        return value

    def close() -> None:
        state.closed += 1

    return Services(
        retriever=state.retriever,
        model=state.model,
        config=CONFIG,
        k=8,
        documents={DOC: "Microsoft", "3M_2023Q2_10Q": "3M"},
        collection="finrag_chunks",
        count_points=count,
        close=close,
    )


def rate_limit_error() -> openai.RateLimitError:
    request = httpx.Request("POST", "http://provider/chat")
    response = httpx.Response(429, headers={"retry-after": "30"}, request=request)
    return openai.RateLimitError("rate limited", response=response, body=None)
