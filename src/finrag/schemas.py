"""Data contracts passed between FinRAG pipeline stages."""

from pydantic import BaseModel, ConfigDict, Field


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
