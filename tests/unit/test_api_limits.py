"""Demo limits seen through the API: 429 with Retry-After, before any retrieval or model call."""

from fastapi.testclient import TestClient
from pydantic import SecretStr

from api_fakes import DOC, State, fake_services
from finrag.api.app import create_app
from finrag.api.limits import DemoLimits
from finrag.api.services import demo_limits
from finrag.settings import Settings

ANSWER = {"question": "What was total cost of revenue?", "doc_name": DOC}
SEARCH = {"question": "What was total cost of revenue?", "doc_name": DOC}


def client_with(state: State, limits: DemoLimits) -> TestClient:
    services = fake_services(state)
    services.limits = limits
    return TestClient(create_app(lambda: services))


def test_per_client_limit_is_429_before_any_work() -> None:
    state = State()
    with client_with(state, DemoLimits(per_client_per_minute=1)) as client:
        assert client.post("/v1/answer", json=ANSWER).status_code == 200
        refused = client.post("/v1/answer/stream", json=ANSWER)
    assert refused.status_code == 429
    assert refused.json()["detail"]["code"] == "demo_limit"
    assert int(refused.headers["Retry-After"]) > 0
    assert len(state.retriever.doc_names) == 1  # the refused request never searched


def test_daily_budget_counts_answers_but_not_searches() -> None:
    state = State()
    with client_with(state, DemoLimits(answers_per_day=1)) as client:
        assert client.post("/v1/search", json=SEARCH).status_code == 200
        assert client.post("/v1/answer", json=ANSWER).status_code == 200
        refused = client.post("/v1/answer", json=ANSWER)
        assert client.post("/v1/search", json=SEARCH).status_code == 200
    assert refused.status_code == 429
    assert "midnight UTC" in refused.json()["detail"]["message"]


def settings(**limits: int) -> Settings:
    return Settings(
        llm_base_url="http://llm.invalid/v1",
        llm_api_key=SecretStr("x"),
        llm_model="x",
        **limits,
    )


def test_limits_are_off_unless_configured() -> None:
    assert demo_limits(settings()) is None
    built = demo_limits(settings(demo_requests_per_minute=5, demo_answers_per_day=100))
    assert built is not None
    assert (built.per_client_per_minute, built.answers_per_day) == (5, 100)
