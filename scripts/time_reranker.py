"""Time cross-encoder reranking of 30 candidates on a few tuning questions."""

import time

from finrag.evaluation.download import QUESTIONS_FILE
from finrag.evaluation.financebench import load_questions
from finrag.evaluation.split import load_split
from finrag.indexing.embedders import embed_query, load_embedders
from finrag.indexing.qdrant_store import open_client
from finrag.retrieval.rerank import load_reranker, rerank
from finrag.retrieval.search import build_filter, search_dense
from finrag.settings import get_settings

MODELS = ("Xenova/ms-marco-MiniLM-L-6-v2", "BAAI/bge-reranker-base")
N_QUESTIONS = 5


def main() -> None:
    """Seconds per question to rerank the top 30 dense candidates, for each model."""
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
        candidates = [
            (
                q,
                search_dense(
                    client,
                    settings.collection,
                    embed_query(embedders, q.question)[0],
                    settings.rerank_candidates,
                    build_filter(q.doc_name),
                ),
            )
            for q in questions
        ]
    finally:
        client.close()

    for model_name in MODELS:
        reranker = load_reranker(model_name)
        rerank(reranker, "warm up", candidates[0][1][:2], settings.embed_header)
        start = time.perf_counter()
        for question, hits in candidates:
            rerank(reranker, question.question, hits, settings.embed_header)
        per_question = (time.perf_counter() - start) / len(candidates)
        print(f"{model_name}: {per_question:.2f} s per question (30 candidates)")


if __name__ == "__main__":
    main()
