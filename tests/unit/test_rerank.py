"""Unit tests for reranking, with a fake cross-encoder."""

from collections.abc import Iterable

from finrag.retrieval.rerank import rerank
from finrag.schemas import Chunk, SearchHit


class KeywordScorer:
    """Fake cross-encoder: score = how often 'capex' appears in the document."""

    def rerank(self, query: str, documents: Iterable[str], batch_size: int = 16) -> Iterable[float]:
        return [float(doc.lower().count("capex")) for doc in documents]


def hit(chunk_id: str, text: str) -> SearchHit:
    chunk = Chunk(
        chunk_id=chunk_id,
        doc_name="ACME_2022_10K",
        company="Acme",
        page=0,
        kind="text",
        text=text,
        n_tokens=12,
    )
    return SearchHit(chunk=chunk, score=0.0)


def test_rerank_orders_by_new_score_with_id_tie_break() -> None:
    hits = [hit("a", "no match"), hit("b", "capex capex"), hit("c", "capex"), hit("d", "capex")]

    ranked = rerank(KeywordScorer(), "capex?", hits, with_header=False)

    assert [h.chunk.chunk_id for h in ranked] == ["b", "c", "d", "a"]
    assert ranked[0].score == 2.0


def test_rerank_empty_input() -> None:
    assert rerank(KeywordScorer(), "q", [], with_header=False) == []
