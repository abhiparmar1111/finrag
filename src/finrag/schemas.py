"""Data contracts passed between FinRAG pipeline stages."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

ChunkKind = Literal["text", "table"]


class PageText(BaseModel):
    """Plain text of one PDF page."""

    model_config = ConfigDict(frozen=True)

    doc_name: str
    page: int = Field(ge=0, description="0-based PyMuPDF page index (ADR 0001)")
    text: str


class TableBlock(BaseModel):
    """One table parsed by Docling, as Markdown, on a 0-based page."""

    model_config = ConfigDict(frozen=True)

    doc_name: str
    page: int = Field(ge=0, description="0-based page index: Docling page_no - 1 (ADR 0002)")
    table_index: int = Field(ge=0, description="Position of the table within the document")
    markdown: str
    n_rows: int = Field(ge=0)
    n_cols: int = Field(ge=0)
    page_overlap: float = Field(
        ge=0.0, le=1.0, description="Token overlap with PyMuPDF text on `page`"
    )


class Chunk(BaseModel):
    """One retrievable unit: a window of page text or (part of) a table, on one page."""

    model_config = ConfigDict(frozen=True)

    chunk_id: str = Field(description="Deterministic UUID from doc, kind, page and position")
    doc_name: str
    company: str
    page: int = Field(ge=0, description="0-based page index (ADR 0001)")
    kind: ChunkKind
    text: str
    n_tokens: int = Field(gt=0)
    context: str = Field(
        default="",
        description="Retrieval header (filing, section, units); empty for v1 chunks (ADR 0012)",
    )


class SearchHit(BaseModel):
    """One retrieved chunk with the score from the step that ranked it."""

    model_config = ConfigDict(frozen=True)

    chunk: Chunk
    score: float
