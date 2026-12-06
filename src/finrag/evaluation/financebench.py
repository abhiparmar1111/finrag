"""FinanceBench data models and JSONL loaders."""

from pathlib import Path

from pydantic import BaseModel, ConfigDict

from finrag.jsonl import read_jsonl


class Evidence(BaseModel):
    """One piece of supporting evidence for a question: a passage on a filing page."""

    model_config = ConfigDict(frozen=True)

    evidence_text: str
    doc_name: str
    evidence_page_num: int
    evidence_text_full_page: str


class Question(BaseModel):
    """One FinanceBench question with its gold answer and evidence pages."""

    model_config = ConfigDict(frozen=True)

    financebench_id: str
    question: str
    answer: str
    question_type: str
    question_reasoning: str | None = None
    company: str
    doc_name: str
    evidence: tuple[Evidence, ...]

    @property
    def evidence_pages(self) -> set[tuple[str, int]]:
        """(doc_name, page) pairs that count as a correct retrieval for this question."""
        return {(e.doc_name, e.evidence_page_num) for e in self.evidence}


class DocumentInfo(BaseModel):
    """Metadata for one filing: company, type, fiscal period and source link."""

    model_config = ConfigDict(frozen=True)

    doc_name: str
    company: str
    gics_sector: str
    doc_type: str
    doc_period: int
    doc_link: str


def load_questions(path: Path) -> list[Question]:
    """Load FinanceBench questions from the open-source JSONL file."""
    return read_jsonl(path, Question)


def load_documents(path: Path) -> list[DocumentInfo]:
    """Load FinanceBench questions from the document information JSONL file."""
    return read_jsonl(path, DocumentInfo)
