"""The API's public contract: request and response bodies, kept apart from internal models.

Internal types (Chunk, Answer) can change; these only change with an API version, so a client
never breaks because of a refactor. Pages here are 1-based, as a reader sees them in the PDF.
"""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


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
