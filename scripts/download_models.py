"""Download the models the API loads into FASTEMBED_CACHE_PATH (run at image build time).

    FASTEMBED_CACHE_PATH=/opt/models python scripts/download_models.py

Calls the server's own `build_retriever`, so the image holds exactly the models the code
loads: no model names are repeated here. The LLM settings are placeholders because nothing
here calls the LLM, and an in-memory Qdrant stands in for the server.
"""

import logging
import os

from pydantic import SecretStr
from qdrant_client import QdrantClient

from finrag.retrieval.pipeline import build_retriever
from finrag.settings import Settings


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    settings = Settings(
        llm_base_url="http://unused.invalid/v1",
        llm_api_key=SecretStr("unused"),
        llm_model="unused",
    )
    client = QdrantClient(":memory:")
    try:
        build_retriever(settings, client)
    finally:
        client.close()
    logging.info(
        "models ready in %s: %s, BM25, %s",
        os.environ.get("FASTEMBED_CACHE_PATH", "the default cache"),
        settings.embed_model,
        settings.reranker_model,
    )


if __name__ == "__main__":
    main()
