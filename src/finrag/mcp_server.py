"""MCP server: FinRAG's filings, search and cited answers as tools for MCP clients.

    uv run python -m finrag.mcp_server          # stdio, for Claude Desktop and other clients

The tools call the same functions as the HTTP API (`finrag.api.answering`), with the same
services, so an answer through MCP is the answer the API and the evaluation describe.
On stdio, stdout carries the protocol: logs go to stderr only.
"""

import logging
import sys
from collections.abc import Callable
from typing import Annotated

import openai
from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp.types import ToolAnnotations
from pydantic import Field

from finrag.api import answering
from finrag.api.schemas import AnswerResponse, DocumentInfo, SearchResponse
from finrag.api.services import Services, load_services
from finrag.ingest.enrich import filing_label
from finrag.settings import get_settings

logger = logging.getLogger(__name__)

INSTRUCTIONS = """FinRAG answers questions about one SEC filing (10-K, 10-Q, 8-K, earnings release)
from the FinanceBench set, citing every figure to a page.
1. Call list_filings to find the doc_name (for example MICROSOFT_2016_10K).
2. Call answer_question with that doc_name; cite its page numbers when you use its figures.
Use search_filing to inspect the retrieved pages directly. Answers can be wrong: the cited
pages are the evidence. The language model is on a free tier: about one answer a minute."""

Question = Annotated[str, Field(min_length=3, max_length=1000, description="The question")]
DocName = Annotated[str, Field(description="A doc_name from list_filings")]

READ_ONLY = ToolAnnotations(read_only_hint=True, idempotent_hint=True, open_world_hint=False)


def tool_error(tool: str, exc: Exception) -> ToolError:
    """Errors a client can act on keep their message; anything else is logged in full and
    reported generically, so internals never reach the client."""
    if isinstance(exc, answering.UnknownFilingError):
        logger.info("%s: %s", tool, exc)
        return ToolError(str(exc))
    if isinstance(exc, openai.OpenAIError):
        error = answering.provider_error(exc)
        logger.warning("%s: provider error (%s): %s", tool, error.code, exc)
        retry = f" Retry in about {round(error.retry_after_s)} s." if error.retry_after_s else ""
        return ToolError(error.message + retry)
    logger.exception("%s failed", tool)
    return ToolError("Unexpected error; see the server log.")


def create_server(services: Callable[[], Services]) -> MCPServer:
    """Build the server; `services` returns the loaded Services (tests pass fakes)."""
    server = MCPServer("finrag", instructions=INSTRUCTIONS)

    @server.tool(annotations=READ_ONLY)
    def list_filings(company: str | None = None) -> list[DocumentInfo]:
        """The filings you can ask about, optionally only those whose company name contains
        `company` (case-insensitive)."""
        wanted = (company or "").lower()
        return [
            DocumentInfo(doc_name=name, company=owner, filing=filing_label(name))
            for name, owner in sorted(services().documents.items())
            if wanted in owner.lower()
        ]

    @server.tool(annotations=READ_ONLY)
    def search_filing(
        question: Question,
        doc_name: DocName | None = None,
        limit: Annotated[int, Field(ge=1, le=30)] = 5,
    ) -> SearchResponse:
        """Retrieval only: the most relevant pages for a question, ranked, with their text.
        Without doc_name it searches all filings."""
        try:
            return answering.search(services(), question, doc_name, limit)
        except Exception as exc:
            raise tool_error("search_filing", exc) from exc

    @server.tool(annotations=ToolAnnotations(read_only_hint=True, open_world_hint=True))
    def answer_question(question: Question, doc_name: DocName) -> AnswerResponse:
        """Answer from one filing. Returns the answer with [n] citations, each resolved to a
        1-based page, plus the sources. `refused` is true when the filing's retrieved pages
        do not contain the answer."""
        try:
            return answering.answer(services(), question, doc_name, k=None)
        except Exception as exc:
            raise tool_error("answer_question", exc) from exc

    return server


def main() -> None:
    logging.basicConfig(
        level=logging.INFO, stream=sys.stderr, format="%(asctime)s %(levelname)s %(message)s"
    )
    loaded = load_services(get_settings())  # fail at startup, not on the first tool call
    try:
        create_server(lambda: loaded).run("stdio")
    finally:
        loaded.close()


if __name__ == "__main__":
    main()
