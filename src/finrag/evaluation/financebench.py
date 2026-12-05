"""FinanceBench data models and JSONL loaders."""

from pathlib import Path

from pydantic import BaseModel, ConfigDict, ValidationError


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


def read_jsonl[ModelT: BaseModel](path: Path, model: type[ModelT]) -> list[ModelT]:
    """Read a JSONL file, validating each non-empty line as `model`."""
    records: list[ModelT] = []
    with path.open(encoding="utf-8") as file:
        for line_no, line in enumerate(file, start=1):
            if not line.strip():
                continue
            try:
                records.append(model.model_validate_json(line))
            except ValidationError as exc:
                raise ValueError(f"{path}:{line_no}: invalid {model.__name__} record") from exc
    return records


def load_questions(path: Path) -> list[Question]:
    """Load FinanceBench questions from the open-source JSONL file."""
    return read_jsonl(path, Question)


def load_documents(path: Path) -> list[DocumentInfo]:
    """Load FinanceBench questions from the document information JSONL file."""
    return read_jsonl(path, DocumentInfo)
