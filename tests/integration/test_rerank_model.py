"""Integration test: the real cross-encoder prefers the relevant passage."""

import pytest

from finrag.retrieval.rerank import load_reranker

pytestmark = pytest.mark.integration


def test_reranker_prefers_relevant_passage() -> None:
    reranker = load_reranker("Xenova/ms-marco-MiniLM-L-6-v2")
    question = "What were the capital expenditures in 2018?"
    docs = [
        "Purchases of property, plant and equipment were $1,577 million in 2018.",
        "The company sponsors several defined benefit pension plans for employees.",
    ]

    relevant, unrelated = reranker.rerank(question, docs)

    assert relevant > unrelated
