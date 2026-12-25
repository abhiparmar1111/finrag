"""Ask one question end to end: retrieve, answer with citations, print the result."""

import argparse

from finrag.generation.answer import answer_question, build_chat_model
from finrag.generation.prompt import display_page
from finrag.indexing.qdrant_store import check_ready, open_client
from finrag.retrieval.pipeline import SETUPS, build_retriever
from finrag.settings import get_settings


def main() -> None:
    settings = get_settings()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("question")
    parser.add_argument("--doc", default=None, help="restrict retrieval to one filing (doc_name)")
    parser.add_argument("--setup", choices=list(SETUPS), default=settings.answer_setup)
    parser.add_argument("--k", type=int, default=settings.answer_context_chunks)
    parser.add_argument(
        "--show-context", action="store_true", help="print the blocks given to the model"
    )
    args = parser.parse_args()

    config = SETUPS[args.setup]
    model = build_chat_model(settings)
    client = open_client(settings.data_dir / "qdrant", settings.qdrant_url)
    try:
        check_ready(client, settings.collection)
        retriever = build_retriever(settings, client, with_reranker=config.rerank)
        answer = answer_question(args.question, retriever, model, config, args.k, args.doc)
    finally:
        client.close()

    print(answer.text, end="\n\n")
    for c in answer.citations:
        print(f"  [{c.number}] {c.doc_name}, p. {display_page(c.page)}")
    if answer.invalid_citations:
        print(f"  invalid citations (no such block): {answer.invalid_citations}")
    print(
        f"\nsetup={args.setup} k={args.k} refused={answer.refused} "
        f"cache_hit={model.last_hit} "
        f"tokens={getattr(model.inner, 'last_tokens', None)} "
        + " ".join(f"{stage}={ms:.0f}ms" for stage, ms in answer.timings_ms.items())
    )
    if args.show_context:
        print("Context given to the model:")
        for i, hit in enumerate(answer.context, start=1):
            print(
                f"  [{i}] {hit.chunk.doc_name},"
                f" p. {display_page(hit.chunk.page)} ({hit.chunk.kind})"
            )
        print()


if __name__ == "__main__":
    main()
