"""Unit tests for the answer prompt."""

import pytest

from finrag.generation.prompt import (
    NOT_FOUND,
    SYSTEM_PROMPT,
    build_messages,
    context_blocks,
    display_page,
)
from finrag.schemas import Chunk, SearchHit


def hit(page: int, text: str = "Total current assets 57,517") -> SearchHit:
    chunk = Chunk(
        chunk_id=f"c{page}",
        doc_name="PAYPAL_2022_10K",
        company="PayPal",
        page=page,
        kind="table",
        text=text,
        n_tokens=12,
    )
    return SearchHit(chunk=chunk, score=1.0)


def test_pages_are_shown_one_based() -> None:
    assert display_page(60) == 61
    assert context_blocks([hit(60)], limit=1)[0].startswith("[1] PAYPAL_2022_10K, p. 61\n")


def test_blocks_are_numbered_from_one_and_limited() -> None:
    blocks = context_blocks([hit(1), hit(2), hit(3)], limit=2)

    assert [b.split("]")[0] for b in blocks] == ["[1", "[2"]


def test_limit_must_be_positive() -> None:
    with pytest.raises(ValueError):
        context_blocks([hit(1)], limit=0)


def test_messages_hold_rules_context_and_question() -> None:
    messages = build_messages("Is working capital positive?", context_blocks([hit(60)], 1))

    assert messages[0] == {"role": "system", "content": SYSTEM_PROMPT}
    assert messages[1]["role"] == "user"
    user = str(messages[1]["content"])
    assert user.startswith("Context:\n\n[1] PAYPAL_2022_10K, p. 61")
    assert user.endswith("Question: Is working capital positive?")
    assert NOT_FOUND in SYSTEM_PROMPT


def test_empty_context_is_an_error() -> None:
    with pytest.raises(ValueError):
        build_messages("q", [])
