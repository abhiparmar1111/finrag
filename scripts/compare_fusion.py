"""Check our RRF against Qdrant's built-in RRF on a few tuning questions (correctness only)."""

import math

from qdrant_client import models

from finrag.evaluation.download import QUESTIONS_FILE
from finrag.evaluation.financebench import load_questions
from finrag.evaluation.split import load_split
from finrag.indexing.embedders import embed_query, load_embedders
from finrag.indexing.qdrant_store import DENSE, SPARSE, open_client
from finrag.retrieval.fusion import reciprocal_rank_fusion
from finrag.retrieval.search import build_filter, search_bm25, search_dense
from finrag.settings import get_settings

N_QUESTIONS = 10
CANDIDATES = 30


def main() -> None:
    """For each question, compare our fused top 10 with Qdrant's (k=60 1-based = k=61 0-based)."""
    settings = get_settings()
    tune, _ = load_split()
    questions = [
        q
        for q in load_questions(settings.data_dir / "raw" / "financebench" / QUESTIONS_FILE)
        if q.financebench_id in tune
    ][:N_QUESTIONS]
    embedders = load_embedders(settings.embed_model)
    client = open_client(settings.data_dir / "qdrant", settings.qdrant_url)
    try:
        for question in questions:
            dense, sparse = embed_query(embedders, question.question)
            flt = build_filter(question.doc_name)
            bm25_ids = [
                h.chunk.chunk_id
                for h in search_bm25(client, settings.collection, sparse, CANDIDATES, flt)
            ]
            dense_ids = [
                h.chunk.chunk_id
                for h in search_dense(client, settings.collection, dense, CANDIDATES, flt)
            ]
            ours = reciprocal_rank_fusion([bm25_ids, dense_ids], k=60)[:10]

            theirs = client.query_points(
                collection_name=settings.collection,
                prefetch=[
                    models.Prefetch(query=sparse, using=SPARSE, limit=CANDIDATES, filter=flt),
                    models.Prefetch(query=dense, using=DENSE, limit=CANDIDATES, filter=flt),
                ],
                query=models.RrfQuery(rrf=models.Rrf(k=61)),
                limit=10,
            ).points

            same_scores = all(
                math.isclose(a, b.score, rel_tol=1e-6)
                for (_, a), b in zip(ours, theirs, strict=True)
            )
            same_order = [i for i, _ in ours] == [str(p.id) for p in theirs]
            same_set = {i for i, _ in ours} == {str(p.id) for p in theirs}
            print(
                print(
                    f"{question.financebench_id}: same order={same_order} "
                    f"same set={same_set} same scores={same_scores}"
                )
            )
    finally:
        client.close()


if __name__ == "__main__":
    main()
