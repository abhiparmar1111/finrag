"""The API's public contract: request and response bodies, kept apart from internal models.

Internal types (Chunk, Answer) can change; these only change with an API version, so a client
never breaks because of a refactor. Pages here are 1-based, as a reader sees them in the PDF.
"""

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints


class ApiModel(BaseModel):
    """Base for API bodies: unknown fields in a request are an error, not silently ignored."""

    model_config = ConfigDict(extra="forbid", frozen=True)


class Health(ApiModel):
    status: Literal["ok"] = "ok"


class Readiness(ApiModel):
    status: Literal["ready", "not_ready"]
    collection: str
    points: int | None = Field(description="Chunks in the collection; None if unreachable")
    detail: str | None = None


class DocumentInfo(ApiModel):
    doc_name: str = Field(examples=["MICROSOFT_2016_10K"])
    company: str = Field(examples=["Microsoft"])
    filing: str = Field(examples=["10-K FY2016"])


class Documents(ApiModel):
    documents: list[DocumentInfo]


Question = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=3, max_length=1000),
    Field(examples=["What was Microsoft's total cost of revenue in FY2016?"]),
]


class SearchRequest(ApiModel):
    question: Question
    doc_name: str | None = Field(
        default=None, description="Limit the search to one filing; all filings if omitted"
    )
    limit: int = Field(default=10, ge=1, le=30)


class AnswerRequest(ApiModel):
    question: Question
    doc_name: str = Field(
        description="The filing to answer from (single-filing scope, as evaluated)",
        examples=["MICROSOFT_2016_10K"],
    )
    k: int | None = Field(default=None, ge=1, le=20, description="Context chunks; default 8")


class Source(ApiModel):
    """One retrieved chunk; in an answer, `number` is what the [n] citations refer to."""

    number: int
    doc_name: str
    page: int = Field(description="1-based page number, as shown in the PDF")
    kind: Literal["text", "table"]
    score: float
    text: str = Field(description="The chunk text, cut to 600 characters")


class SearchResponse(ApiModel):
    hits: list[Source]
    timings_ms: dict[str, float]


class Citation(ApiModel):
    number: int
    doc_name: str
    page: int = Field(description="1-based page number")


class Figure(ApiModel):
    """One figure from the answer, checked against the sources' text by value."""

    text: str = Field(description="As written in the answer")
    status: Literal["cited", "other_source", "not_found"] = Field(
        description="cited: on a cited source; other_source: only on an uncited source; "
        "not_found: on no source (usually calculated, so check by hand)"
    )
    sources: list[int] = Field(description="Numbers of the sources whose text contains it")


class AnswerResponse(ApiModel):
    question: str
    doc_name: str
    answer: str
    citations: list[Citation]
    invalid_citations: list[int] = Field(description="[n] numbers with no matching source")
    figures: list[Figure]
    support: float | None = Field(
        description="Share of the answer's figures found on a cited source; None if it has none"
    )
    refused: bool = Field(description="The model said the filing does not contain the answer")
    sources: list[Source]
    model: str
    prompt_version: str
    cached: bool
    timings_ms: dict[str, float]


class StreamError(ApiModel):
    code: Literal["rate_limited", "provider_unavailable", "internal", "demo_limit"]
    message: str
    retry_after_s: float | None = None
