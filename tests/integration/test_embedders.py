"""Integration test: real dense and BM25 models (downloaded once)."""

import pytest

from finrag.indexing.embedders import embed_documents, embed_query, load_embedders

pytestmark = pytest.mark.integration


def test_document_and_query_vectors() -> None:
    embedders = load_embedders("BAAI/bge-small-en-v1.5")

    [(dense, sparse)] = list(embed_documents(embedders, ["Capital expenditure was 1,577"], 8))
    query_dense, query_sparse = embed_query(embedders, "capital expenditure capital")

    assert len(dense) == len(query_dense) == 384
    assert len(sparse.indices) > 0
    assert set(query_sparse.values) == {1.0}
