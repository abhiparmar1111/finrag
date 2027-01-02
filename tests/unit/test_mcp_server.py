"""MCP server tests: tools listed with schemas, and called in-process with fake services."""

import asyncio
from typing import Any

import pytest
from mcp.server.mcpserver.exceptions import ToolError

from api_fakes import DOC, State, fake_services, rate_limit_error
from finrag.mcp_server import create_server


def call(state: State, tool: str, arguments: dict[str, Any]) -> Any:
    server = create_server(lambda: fake_services(state))
    result = asyncio.run(server.call_tool(tool, arguments))
    assert not result.is_error
    return result.structured_content


def test_tools_are_listed_read_only_with_schemas() -> None:
    server = create_server(lambda: fake_services(State()))
    tools = {tool.name: tool for tool in asyncio.run(server.list_tools())}

    assert set(tools) == {"list_filings", "search_filing", "answer_question"}
    assert all(tool.annotations and tool.annotations.read_only_hint for tool in tools.values())
    assert tools["answer_question"].input_schema["required"] == ["question", "doc_name"]
    assert tools["answer_question"].output_schema is not None


def test_list_filings_filters_by_company() -> None:
    state = State()
    assert [f["doc_name"] for f in call(state, "list_filings", {})["result"]] == [
        "3M_2023Q2_10Q",
        DOC,
    ]
    filtered = call(state, "list_filings", {"company": "micro"})["result"]
    assert filtered == [{"doc_name": DOC, "company": "Microsoft", "filing": "10-K FY2016"}]


def test_search_filing_returns_ranked_pages() -> None:
    hits = call(State(), "search_filing", {"question": "cost of revenue", "limit": 1})["hits"]
    assert [(h["number"], h["page"]) for h in hits] == [(1, 52)]


def test_answer_question_matches_the_api() -> None:
    body = call(State(), "answer_question", {"question": "Cost of revenue?", "doc_name": DOC})
    assert body["answer"] == "Total cost of revenue was $32,780 million [1] [9]."
    assert body["citations"] == [{"number": 1, "doc_name": DOC, "page": 52}]
    assert body["invalid_citations"] == [9]


def test_unknown_filing_and_provider_limits_become_tool_errors() -> None:
    server = create_server(lambda: fake_services(State()))
    with pytest.raises(ToolError, match="unknown doc_name 'NOPE'"):
        asyncio.run(
            server.call_tool("answer_question", {"question": "Revenue?", "doc_name": "NOPE"})
        )

    limited = State()
    limited.model.error = rate_limit_error()
    server = create_server(lambda: fake_services(limited))
    with pytest.raises(ToolError, match=r"rate limit .* Retry in about 30 s"):
        asyncio.run(server.call_tool("answer_question", {"question": "Revenue?", "doc_name": DOC}))


def test_arguments_are_validated() -> None:
    server = create_server(lambda: fake_services(State()))
    with pytest.raises(ToolError):
        asyncio.run(server.call_tool("answer_question", {"question": "x", "doc_name": DOC}))
