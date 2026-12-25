"""Unit tests for answer generation and citation checking (fake model, no network)."""

from openai.types.chat import ChatCompletionMessageParam

from finrag.generation.answer import (
    Citation,
    generate,
    is_refusal,
    normalize_citations,
    parse_citations,
)
from finrag.schemas import Chunk, SearchHit


def hit(doc: str, page: int) -> SearchHit:
    chunk = Chunk(
        chunk_id=f"{doc}-{page}",
        doc_name=doc,
        company="C",
        page=page,
        kind="text",
        text=f"text of {doc} p{page}",
        n_tokens=12,
    )
    return SearchHit(chunk=chunk, score=1.0)


CONTEXT = [hit("A", 10), hit("A", 11), hit("B", 3)]


class FixedReply:
    """Fake ChatModel that returns a set reply and remembers what it was sent."""

    name = "fake-model"

    def __init__(self, reply: str) -> None:
        self.reply = reply
        self.sent: list[ChatCompletionMessageParam] = []

    @property
    def params(self) -> dict[str, object]:
        return {"temperature": 0.0}

    def complete(self, messages: list[ChatCompletionMessageParam]) -> str:
        self.sent = messages
        return self.reply


def test_citations_in_every_form_resolve_to_pages() -> None:
    citations, invalid = parse_citations("x [1] y [2][3] z [1, 4] w [3]", CONTEXT)

    assert citations == [Citation(1, "A", 10), Citation(2, "A", 11), Citation(3, "B", 3)]
    assert invalid == [4]


def test_no_citations() -> None:
    assert parse_citations("no brackets here", CONTEXT) == ([], [])


def test_refusal_detection() -> None:
    assert is_refusal("Not found in the filing.")
    assert is_refusal("  Not found in the filing")
    assert not is_refusal("Working capital was positive [1].")


def test_generate_uses_top_k_and_checks_citations() -> None:
    model = FixedReply("Positive: 57,517 - 45,101 = 12,416 [2]; see also [3].")

    answer = generate("Is working capital positive?", CONTEXT, model, k=2)

    assert [h.chunk.page for h in answer.context] == [10, 11]
    assert answer.citations == [Citation(2, "A", 11)]
    assert answer.invalid_citations == [3]  # block 3 was not given to the model
    assert not answer.refused
    assert "[3]" not in str(model.sent[1]["content"])
    assert "llm" in answer.timings_ms


def test_lenticular_citations_are_normalised() -> None:
    assert normalize_citations("rev $6,489M【3†L1-L4】 and 【1】") == ("rev $6,489M[3] and [1]")


def test_generate_normalises_and_counts_reformatted_citations() -> None:
    answer = generate("q", CONTEXT, FixedReply("x【2†L1-L4】 y [1]"), k=3)

    assert answer.text == "x[2] y [1]"
    assert [c.number for c in answer.citations] == [2, 1]
    assert answer.reformatted_citations == 1
