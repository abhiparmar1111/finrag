"""API tests with fake services: no Qdrant, no model download, no network."""

import json
from collections.abc import Iterator
from typing import Any

import pytest
from fastapi.testclient import TestClient

from api_fakes import DOC, REPLY, State, fake_services, rate_limit_error
from finrag.api.app import create_app


@pytest.fixture
def state() -> State:
    return State()


@pytest.fixture
def client(state: State) -> Iterator[TestClient]:
    with TestClient(create_app(lambda: fake_services(state))) as test_client:
        yield test_client


def events(text: str) -> list[tuple[str, Any]]:
    """Parse an SSE body into (event, data) pairs."""
    parsed = []
    for block in text.strip().split("\n\n"):
        lines = dict(line.split(": ", 1) for line in block.splitlines())
        parsed.append((lines["event"], json.loads(lines["data"])))
    return parsed


# ---------------------------------------------------------------- ops and documents


def test_health(client: TestClient) -> None:
    assert client.get("/health").json() == {"status": "ok"}


def test_ready_when_the_collection_has_points(client: TestClient) -> None:
    response = client.get("/ready")
    assert response.status_code == 200
    assert response.json()["points"] == 39115


@pytest.mark.parametrize(
    ("value", "detail"),
    [(0, "collection is empty"), (ConnectionError("qdrant down"), "qdrant down")],
)
def test_not_ready_returns_503(
    client: TestClient, state: State, value: int | Exception, detail: str
) -> None:
    state.points[0] = value
    response = client.get("/ready")
    assert response.status_code == 503
    assert response.json()["detail"] == detail


def test_documents_are_sorted_with_filing_labels(client: TestClient) -> None:
    assert client.get("/v1/documents").json()["documents"] == [
        {"doc_name": "3M_2023Q2_10Q", "company": "3M", "filing": "10-Q Q2 FY2023"},
        {"doc_name": DOC, "company": "Microsoft", "filing": "10-K FY2016"},
    ]


def test_services_are_closed_on_shutdown(state: State) -> None:
    with TestClient(create_app(lambda: fake_services(state))):
        assert state.closed == 0
    assert state.closed == 1


# ---------------------------------------------------------------- search and answers


def test_search_returns_1_based_pages_and_cut_text(client: TestClient, state: State) -> None:
    body = client.post("/v1/search", json={"question": "cost of revenue", "limit": 2}).json()

    assert [h["page"] for h in body["hits"]] == [52, 17]
    assert [h["number"] for h in body["hits"]] == [1, 2]
    assert len(body["hits"][1]["text"]) == 600
    assert state.retriever.doc_names == [None]  # all filings when doc_name is omitted


def test_answer_normalises_and_checks_citations(client: TestClient) -> None:
    response = client.post(
        "/v1/answer", json={"question": "Cost of revenue FY2016?", "doc_name": DOC}
    )
    body = response.json()

    assert response.status_code == 200
    assert body["answer"] == "Total cost of revenue was $32,780 million [1] [9]."
    assert body["citations"] == [{"number": 1, "doc_name": DOC, "page": 52}]
    assert body["invalid_citations"] == [9]
    assert body["figures"] == [{"text": "32,780", "status": "cited", "sources": [1]}]
    assert body["support"] == 1.0
    assert body["refused"] is False
    assert body["model"] == "fake-model"
    assert set(body["timings_ms"]) == {"retrieval", "rate_limit_wait", "llm", "total"}


def test_rate_limit_wait_is_reported_apart_from_generation(
    client: TestClient, state: State
) -> None:
    state.model.last_wait_s = 2.5
    timings = client.post("/v1/answer", json={"question": "Revenue?", "doc_name": DOC}).json()[
        "timings_ms"
    ]
    assert timings["rate_limit_wait"] == 2500.0
    assert timings["llm"] == 0.0  # the fake answers instantly; the wait is not counted as llm


def test_source_text_collapses_pdf_spacing() -> None:
    from finrag.api.answering import readable

    assert readable("Total\n  \n revenue   85,320", "text") == "Total revenue 85,320"
    table = "| a | b |\n|---|---|"
    assert readable(table, "table") == table


def test_refusal_is_flagged(client: TestClient, state: State) -> None:
    state.model.pieces = ["Not found in the filing."]
    body = client.post("/v1/answer", json={"question": "CEO's favourite colour?", "doc_name": DOC})
    assert body.json()["refused"] is True


@pytest.mark.parametrize(
    "payload",
    [
        {"question": "  ", "doc_name": DOC},  # blank after stripping
        {"question": "x" * 1001, "doc_name": DOC},
        {"question": "Revenue?"},  # doc_name is required for answers
        {"question": "Revenue?", "doc_name": DOC, "k": 0},
        {"question": "Revenue?", "doc_name": DOC, "doc_nmae": "typo"},  # unknown field
    ],
)
def test_invalid_requests_are_422(client: TestClient, payload: dict[str, object]) -> None:
    assert client.post("/v1/answer", json=payload).status_code == 422


def test_unknown_filing_is_404_before_any_work(client: TestClient, state: State) -> None:
    response = client.post("/v1/answer", json={"question": "Revenue?", "doc_name": "NOPE_2020_10K"})
    assert response.status_code == 404
    assert state.retriever.doc_names == []


def test_provider_rate_limit_is_429_with_retry_after(client: TestClient, state: State) -> None:
    state.model.error = rate_limit_error()
    response = client.post("/v1/answer", json={"question": "Revenue?", "doc_name": DOC})
    assert response.status_code == 429
    assert response.headers["retry-after"] == "30"
    assert response.json()["detail"]["code"] == "rate_limited"


def test_stream_sends_sources_tokens_then_done(client: TestClient) -> None:
    response = client.post(
        "/v1/answer/stream", json={"question": "Cost of revenue FY2016?", "doc_name": DOC}
    )
    sent = events(response.text)

    assert response.headers["content-type"].startswith("text/event-stream")
    assert [name for name, _ in sent] == ["sources", "token", "token", "token", "done"]
    assert [s["page"] for s in sent[0][1]["sources"]] == [52, 17]
    assert "".join(str(d["text"]) for name, d in sent if name == "token") == "".join(REPLY)
    done = sent[-1][1]
    assert done["answer"] == "Total cost of revenue was $32,780 million [1] [9]."
    assert done["citations"] == [{"number": 1, "doc_name": DOC, "page": 52}]
    assert set(done["timings_ms"]) == {
        "retrieval",
        "rate_limit_wait",
        "llm",
        "first_token",
        "first_token_excl_wait",
        "total",
    }


def test_stream_failure_ends_with_an_error_event(client: TestClient, state: State) -> None:
    state.model.error = rate_limit_error()
    response = client.post("/v1/answer/stream", json={"question": "Revenue?", "doc_name": DOC})
    sent = events(response.text)

    assert response.status_code == 200  # headers were already sent when the model failed
    assert [name for name, _ in sent] == ["sources", "token", "error"]
    assert sent[-1][1] == {
        "code": "rate_limited",
        "message": "The language model's rate limit was reached; try again later.",
        "retry_after_s": 30.0,
    }


def test_openapi_lists_every_route(client: TestClient) -> None:
    paths = set(client.get("/openapi.json").json()["paths"])
    assert {
        "/health",
        "/ready",
        "/v1/documents",
        "/v1/search",
        "/v1/answer",
        "/v1/answer/stream",
    } <= paths


def test_web_page_is_served_with_a_strict_content_security_policy(client: TestClient) -> None:
    page = client.get("/")
    assert page.status_code == 200
    assert page.headers["content-type"].startswith("text/html")
    assert '<script src="/static/app.js"' in page.text
    policy = page.headers["content-security-policy"]
    assert "script-src 'self'" in policy and "unsafe-inline" not in policy

    script = client.get("/static/app.js")
    assert script.status_code == 200
    assert "javascript" in script.headers["content-type"]
    assert "innerHTML" not in script.text  # model text is never inserted as HTML
    assert client.get("/static/style.css").status_code == 200
