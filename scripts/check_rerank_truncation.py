"""How many (question, candidate) pairs exceed the reranker's 512-token input?"""

from tokenizers import Tokenizer

from finrag.evaluation.download import QUESTIONS_FILE
from finrag.evaluation.financebench import load_questions
from finrag.evaluation.split import load_split
from finrag.indexing.build import embedding_text
from finrag.indexing.qdrant_store import open_client
from finrag.retrieval.pipeline import SETUPS, build_retriever
from finrag.settings import get_settings

MAX_TOKENS = 512


def main() -> None:
    settings = get_settings()
    tune, _ = load_split()
    path = settings.data_dir / "raw" / "financebench" / QUESTIONS_FILE
    questions = [q for q in load_questions(path) if q.financebench_id in tune]

    tokenizer = Tokenizer.from_pretrained(settings.reranker_model)
    tokenizer.no_truncation()

    lengths: list[int] = []
    long_questions = 0
    client = open_client(settings.data_dir / "qdrant", settings.qdrant_url)
    try:
        retriever = build_retriever(settings, client, with_reranker=False)
        for q in questions:
            pool = retriever.search(q.question, SETUPS["dense"]).candidates
            pair_lengths = [
                len(
                    tokenizer.encode(
                        q.question, embedding_text(hit.chunk, settings.embed_header)
                    ).ids
                )
                for hit in pool
            ]
            lengths += pair_lengths
            long_questions += any(n > MAX_TOKENS for n in pair_lengths)
    finally:
        client.close()

    over = sum(n > MAX_TOKENS for n in lengths)
    print(
        f"{over}/{len(lengths)} pairs exceed {MAX_TOKENS} tokens "
        f"({long_questions}/{len(questions)} questions affected);"
        f"longest pair {max(lengths)} tokens"
    )


if __name__ == "__main__":
    main()
