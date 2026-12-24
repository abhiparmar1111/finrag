"""Why did the table route change nothing? Diagnose on the tuning split's numeric questions."""

from collections import Counter

from qdrant_client import QdrantClient, models

from finrag.evaluation.download import QUESTIONS_FILE
from finrag.evaluation.financebench import load_questions
from finrag.evaluation.retrieval_eval import numeric_labels
from finrag.evaluation.split import load_split
from finrag.indexing.qdrant_store import check_ready, open_client
from finrag.retrieval.pipeline import SETUPS, build_retriever
from finrag.retrieval.search import build_filter, search_dense
from finrag.schemas import SearchHit
from finrag.settings import get_settings

DEPTH = 100
BUCKETS = ((10, "1-10"), (20, "11-20"), (50, "21-50"), (DEPTH, f"51-{DEPTH}"))
TOP_FILINGS = 3
VARIANTS_N = (10, 20, 50)


def has_table_chunk(client: QdrantClient, collection: str, doc: str, page: int) -> bool:
    """Does the index hold a table chunk for this page?"""
    page_filter = models.Filter(
        must=[
            models.FieldCondition(key="doc_name", match=models.MatchValue(value=doc)),
            models.FieldCondition(key="page", match=models.MatchValue(value=page)),
            models.FieldCondition(key="kind", match=models.MatchValue(value="table")),
        ]
    )
    return client.count(collection_name=collection, count_filter=page_filter, exact=True).count > 0


def bucket(rank: int | None) -> str:
    """Rank of the first gold page in the table search, as a range."""
    if rank is None:
        return f"not in top {DEPTH}"
    return next(label for limit, label in BUCKETS if rank <= limit)


def filing_filter(docs: list[str]) -> models.Filter:
    """Table chunks from any of these filings."""
    return models.Filter(
        must=[
            models.FieldCondition(key="doc_name", match=models.MatchAny(any=docs)),
            models.FieldCondition(key="kind", match=models.MatchValue(value="table")),
        ]
    )


def first_filings(hits: list[SearchHit], k: int) -> list[str]:
    """The k highest-ranked distinct filings in a ranked list."""
    return list(dict.fromkeys(hit.chunk.doc_name for hit in hits))[:k]


def main() -> None:
    settings = get_settings()
    tune, _ = load_split()
    labels = numeric_labels()
    path = settings.data_dir / "raw" / "financebench" / QUESTIONS_FILE
    questions = [
        q for q in load_questions(path) if q.financebench_id in tune and labels[q.financebench_id]
    ]

    client = open_client(settings.data_dir / "qdrant", settings.qdrant_url)
    try:
        check_ready(client, settings.collection)
        retriever = build_retriever(settings, client, with_reranker=False)

        with_table = sum(
            any(has_table_chunk(client, settings.collection, d, p) for d, p in q.evidence_pages)
            for q in questions
        )
        print(f"(C) gold page has a table chunk: {with_table}/{len(questions)}")

        pool_misses = gold_filing_found = 0
        new_gold: Counter[str] = Counter()

        for q in questions:
            pool = retriever.search(q.question, SETUPS["dense"]).candidates
            pool_pages = {(h.chunk.doc_name, h.chunk.page) for h in pool}

            missing = q.evidence_pages - pool_pages
            if missing:
                pool_misses += 1

            vector = retriever.embed_dense(q.question)
            filings = first_filings(pool, TOP_FILINGS)
            gold_filing_found += any(doc in filings for doc, _ in q.evidence_pages)

            searches = {
                "global": search_dense(
                    client,
                    settings.collection,
                    vector,
                    DEPTH,
                    build_filter(None, kind="table"),
                ),
                f"top-{TOP_FILINGS} filings": search_dense(
                    client,
                    settings.collection,
                    vector,
                    DEPTH,
                    filing_filter(filings),
                ),
            }

            for variant, tables in searches.items():
                for n in VARIANTS_N:
                    added = {(h.chunk.doc_name, h.chunk.page) for h in tables[:n]} - pool_pages
                    new_gold[f"{variant}, N={n}"] += bool(added & q.evidence_pages)

        print(f"\n[all filings] dense pool misses the gold page: {pool_misses}/{len(questions)}")
        print(
            f"[all filings] gold filing among dense's top {TOP_FILINGS} filings: "
            f"{gold_filing_found}/{len(questions)}"
        )
        print("[all filings] questions with a gold page missing from the pool:")
        for key, count in new_gold.items():
            print(f"    {key:>22}: {count}/{pool_misses}")

    finally:
        client.close()


if __name__ == "__main__":
    main()
