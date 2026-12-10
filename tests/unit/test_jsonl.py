"""Unit tests for finrag.jsonl."""

from pathlib import Path

import pytest
from pydantic import ValidationError

from finrag.jsonl import append_jsonl, read_jsonl
from finrag.schemas import PageText, TableBlock


def test_append_then_read_round_trip(tmp_path: Path) -> None:
    path = tmp_path / "out" / "pages.jsonl"
    first = [PageText(doc_name="ACME", page=0, text="Revenue 100")]
    second = [PageText(doc_name="ACME", page=1, text="Costs 40")]

    assert append_jsonl(path, first) == 1
    assert append_jsonl(path, second) == 1

    assert read_jsonl(path, PageText) == first + second


@pytest.mark.parametrize("page", [-1, -5])
def test_negative_page_rejected(page: int) -> None:
    with pytest.raises(ValidationError):
        PageText(doc_name="ACME", page=page, text="x")


def test_page_overlap_must_be_a_fraction() -> None:
    with pytest.raises(ValidationError):
        TableBlock(
            doc_name="ACME",
            page=0,
            table_index=0,
            markdown="| a |",
            n_rows=1,
            n_cols=1,
            page_overlap=1.5,
        )
