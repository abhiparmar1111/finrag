"""Search a few FinanceBench questions by hand: dense and BM25,
with and without the filing filter."""

from qdrant_client import models

from finrag.evaluation.download import QUESTIONS_FILE
from finrag.evaluation.financebench import load_questions
from finrag.indexing.embedders import embed_query, load_embedders
from finrag.indexing.qdrant_store import DENSE, SPARSE, open_client
from finrag.schemas import Chunk
from finrag.settings import get_settings

N_QUESTIONS = 3
TOP_K = 5


def main() -> None:
    """Print the top chunks per search mode and mark evidence pages as HIT."""
    settings = get_settings()
    questions = load_questions(settings.data_dir / "raw" / "financebench" / QUESTIONS_FILE)
    embedders = load_embedders(settings.embed_model)
    client = open_client(settings.data_dir / "qdrant", settings.qdrant_url)
    try:
        for question in questions[:N_QUESTIONS]:
            dense, sparse = embed_query(embedders, question.question)
            one_filing = models.Filter(
                must=[
                    models.FieldCondition(
                        key="doc_name", match=models.MatchValue(value=question.doc_name)
                    )
                ]
            )
            print(f"\n{question.financebench_id}: {question.question}")
            print(f"  evidence: {sorted(question.evidence_pages)}")
            modes: list[
                tuple[str, list[float] | models.SparseVector, str, models.Filter | None]
            ] = [
                ("dense", dense, DENSE, one_filing),
                ("bm25", sparse, SPARSE, one_filing),
                ("dense-all", dense, DENSE, None),
            ]
            for label, query, using, query_filter in modes:
                hits = client.query_points(
                    collection_name=settings.collection,
                    query=query,
                    using=using,
                    query_filter=query_filter,
                    limit=TOP_K,
                    with_payload=True,
                ).points
                for rank, hit in enumerate(hits, start=1):
                    chunk = Chunk.model_validate(hit.payload)
                    mark = (
                        "HIT" if (chunk.doc_name, chunk.page) in question.evidence_pages else "   "
                    )
                    print(
                        f"  {label:<9} #{rank} {mark} {chunk.doc_name:<22} p{chunk.page:<4} "
                        f"{chunk.kind:<5} {hit.score:6.3f}  {chunk.text[:60]!r}"
                    )
    finally:
        client.close()


if __name__ == "__main__":
    main()
