"""API skeleton tests: health, readiness and documents, with fake services (no Qdrant, no LLM)."""

from collections.abc import Iterator
from dataclasses import dataclass, field

import pytest
from fastapi.testclient import TestClient
from openai.types.chat import ChatCompletionMessageParam

from finrag.api.app import create_app
from finrag.api.services import Services
from finrag.retrieval.pipeline import RetrievalConfig, RetrievalResult


class FakeRetriever:
    def search(
        self, question: str, config: RetrievalConfig, doc_name: str | None = None
    ) -> RetrievalResult:
        return RetrievalResult(hits=[], candidates=[], timings_ms={"total": 1.0})


class FakeModel:
    name = "fake-model"

    @property
    def params(self) -> dict[str, object]:
        return {}

    def complete(self, messages: list[ChatCompletionMessageParam]) -> str:
        return "Not found in the filing."

    def stream(self, messages: list[ChatCompletionMessageParam]) -> Iterator[str]:
        yield "Not found in the filing."


@dataclass
class Calls:
    closed: int = 0
    points: list[int | Exception] = field(default_factory=lambda: [39115])


def fake_services(calls: Calls) -> Services:
    def count() -> int:
        value = calls.points[0]
        if isinstance(value, Exception):
            raise value
        return value

    def close() -> None:
        calls.closed += 1

    return Services(
        retriever=FakeRetriever(),
        model=FakeModel(),
        documents={"MICROSOFT_2016_10K": "Microsoft", "3M_2023Q2_10Q": "3M"},
        collection="finrag_chunks",
        count_points=count,
        close=close,
    )


@pytest.fixture
def calls() -> Calls:
    return Calls()


@pytest.fixture
def client(calls: Calls) -> Iterator[TestClient]:
    with TestClient(create_app(lambda: fake_services(calls))) as test_client:
        yield test_client


def test_health(client: TestClient) -> None:
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_ready_when_the_collection_has_points(client: TestClient) -> None:
    response = client.get("/ready")
    assert response.status_code == 200
    assert response.json() == {
        "status": "ready",
        "collection": "finrag_chunks",
        "points": 39115,
        "detail": None,
    }


@pytest.mark.parametrize(
    ("value", "points", "detail"),
    [(0, 0, "collection is empty"), (ConnectionError("qdrant down"), None, "qdrant down")],
)
def test_not_ready_returns_503(
    client: TestClient, calls: Calls, value: int | Exception, points: int | None, detail: str
) -> None:
    calls.points[0] = value
    response = client.get("/ready")
    assert response.status_code == 503
    assert response.json()["status"] == "not_ready"
    assert response.json()["points"] == points
    assert response.json()["detail"] == detail


def test_documents_are_sorted_with_filing_labels(client: TestClient) -> None:
    response = client.get("/v1/documents")
    assert response.status_code == 200
    assert response.json()["documents"] == [
        {"doc_name": "3M_2023Q2_10Q", "company": "3M", "filing": "10-Q Q2 FY2023"},
        {"doc_name": "MICROSOFT_2016_10K", "company": "Microsoft", "filing": "10-K FY2016"},
    ]


def test_services_are_closed_on_shutdown(calls: Calls) -> None:
    with TestClient(create_app(lambda: fake_services(calls))):
        assert calls.closed == 0
    assert calls.closed == 1


def test_openapi_schema_lists_the_routes(client: TestClient) -> None:
    paths = client.get("/openapi.json").json()["paths"]
    assert {"/health", "/ready", "/v1/documents"} <= set(paths)
