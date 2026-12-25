"""Retrieval pipeline: BM25/dense search, RRF, optional table route and reranking."""

import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from functools import partial
from typing import Literal

from qdrant_client import QdrantClient, models

from finrag.indexing.embedders import dense_query, load_embedders, sparse_query
from finrag.retrieval.fusion import reciprocal_rank_fusion
from finrag.retrieval.rerank import CrossEncoder, load_reranker, rerank
from finrag.retrieval.router import is_numeric
from finrag.retrieval.search import build_filter, search_bm25, search_dense
from finrag.schemas import Chunk, SearchHit
from finrag.settings import Settings

TableRoute = Literal["off", "router", "always"]


@dataclass(frozen=True)
class RetrievalConfig:
    """Which stages run. Production uses one configuration; evaluation compares several."""

    name: str
    bm25: bool
    dense: bool
    rerank: bool = False
    candidates: int = 30
    table_route: TableRoute = "off"
    table_candidates: int = 10

    def __post_init__(self) -> None:
        if not (self.bm25 or self.dense):
            raise ValueError(f"{self.name}: enable at least one of bm25 and dense")
        if self.table_route != "off" and not self.rerank:
            raise ValueError(f"{self.name}: the table route needs rerank=True")
        if self.table_candidates < 1:
            raise ValueError(f"{self.name}: table_candidates must be at least 1")


SETUPS: dict[str, RetrievalConfig] = {
    config.name: config
    for config in (
        RetrievalConfig("bm25", bm25=True, dense=False),
        RetrievalConfig("dense", bm25=False, dense=True),
        RetrievalConfig("hybrid", bm25=True, dense=True),
        RetrievalConfig("hybrid_rerank", bm25=True, dense=True, rerank=True),
        RetrievalConfig("dense_rerank", bm25=False, dense=True, rerank=True),
        RetrievalConfig(
            "dense_rerank_table", bm25=False, dense=True, rerank=True, table_route="router"
        ),
        RetrievalConfig(
            "dense_rerank_table_all", bm25=False, dense=True, rerank=True, table_route="always"
        ),
        RetrievalConfig(
            "hybrid_rerank_table", bm25=True, dense=True, rerank=True, table_route="router"
        ),
    )
}


@dataclass(frozen=True)
class RetrievalResult:
    """Final ranking, the candidate pool before reranking, and per-stage times in ms."""

    hits: list[SearchHit]
    candidates: list[SearchHit]
    timings_ms: dict[str, float]
    routed: bool = False


@contextmanager
def timed(timings: dict[str, float], stage: str) -> Iterator[None]:
    """Record how long the `with` block took, in milliseconds, under `stage`."""
    start = time.perf_counter()
    try:
        yield
    finally:
        timings[stage] = (time.perf_counter() - start) * 1000


def fuse(ranked_lists: list[list[SearchHit]]) -> list[SearchHit]:
    """One list passes through unchanged; several are merged with RRF over chunk IDs."""
    if len(ranked_lists) == 1:
        return ranked_lists[0]
    chunks: dict[str, Chunk] = {}
    for hits in ranked_lists:
        for hit in hits:
            chunks.setdefault(hit.chunk.chunk_id, hit.chunk)
    fused = reciprocal_rank_fusion([[hit.chunk.chunk_id for hit in hits] for hits in ranked_lists])
    return [SearchHit(chunk=chunks[chunk_id], score=score) for chunk_id, score in fused]


def add_new(pool: list[SearchHit], extra: list[SearchHit]) -> list[SearchHit]:
    """Keep pool order and append only previously unseen chunks."""
    seen = {hit.chunk.chunk_id for hit in pool}
    merged = list(pool)

    for hit in extra:
        chunk_id = hit.chunk.chunk_id
        if chunk_id not in seen:
            merged.append(hit)
            seen.add(chunk_id)

    return merged


class Retriever:
    """Runs a RetrievalConfig: search, fuse, add tables if routed, optionally rerank."""

    def __init__(
        self,
        client: QdrantClient,
        collection: str,
        embed_dense: Callable[[str], list[float]],
        embed_sparse: Callable[[str], models.SparseVector],
        reranker: CrossEncoder | None,
        with_header: bool,
        router: Callable[[str], bool],
    ) -> None:
        self.client = client
        self.collection = collection
        self.embed_dense = embed_dense
        self.embed_sparse = embed_sparse
        self.reranker = reranker
        self.with_header = with_header
        self.router = router

    def search(
        self, question: str, config: RetrievalConfig, doc_name: str | None = None
    ) -> RetrievalResult:
        """Retrieve for one question; doc_name restricts the search to one filing."""
        timings: dict[str, float] = {}
        start = time.perf_counter()

        query_filter = build_filter(doc_name)
        ranked_lists: list[list[SearchHit]] = []
        dense_vector: list[float] | None = None

        if config.bm25:
            with timed(timings, "bm25"):
                sparse = self.embed_sparse(question)
                ranked_lists.append(
                    search_bm25(
                        self.client,
                        self.collection,
                        sparse,
                        config.candidates,
                        query_filter,
                    )
                )

        if config.dense:
            with timed(timings, "dense"):
                dense_vector = self.embed_dense(question)
                ranked_lists.append(
                    search_dense(
                        self.client,
                        self.collection,
                        dense_vector,
                        config.candidates,
                        query_filter,
                    )
                )

        with timed(timings, "fuse"):
            candidates = fuse(ranked_lists)[: config.candidates]

        routed = config.table_route == "always" or (
            config.table_route == "router" and self.router(question)
        )

        if routed:
            with timed(timings, "table"):
                if dense_vector is None:
                    dense_vector = self.embed_dense(question)

                tables = search_dense(
                    self.client,
                    self.collection,
                    dense_vector,
                    limit=config.table_candidates,
                    query_filter=build_filter(doc_name, kind="table"),
                )

                candidates = add_new(candidates, tables)

        hits = candidates

        if config.rerank:
            if self.reranker is None:
                raise ValueError(f"{config.name} needs a reranker, but none was loaded")

            with timed(timings, "rerank"):
                hits = rerank(
                    self.reranker,
                    question,
                    candidates,
                    self.with_header,
                )

        timings["total"] = (time.perf_counter() - start) * 1000

        return RetrievalResult(
            hits=hits,
            candidates=candidates,
            timings_ms=timings,
            routed=routed,
        )


def build_retriever(
    settings: Settings, client: QdrantClient, with_reranker: bool = True
) -> Retriever:
    """Load the models named in settings and wire them into a Retriever."""
    embedders = load_embedders(settings.embed_model)
    return Retriever(
        client=client,
        collection=settings.collection,
        embed_dense=partial(dense_query, embedders),
        embed_sparse=partial(sparse_query, embedders),
        reranker=load_reranker(settings.reranker_model) if with_reranker else None,
        with_header=settings.embed_header,
        router=is_numeric,
    )
