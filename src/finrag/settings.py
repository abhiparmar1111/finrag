"""Application settings loaded from environment variables and the .env file."""

from functools import lru_cache
from pathlib import Path

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime configuration for FinRAG.

    Each field reads an environment variable named FINRAG_<FIELD_NAME>,
    for example llm_model reads FINRAG_LLM_MODEL.
    """

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        env_prefix="FINRAG_",
        extra="ignore",
    )

    llm_base_url: str = Field(min_length=1)
    llm_api_key: SecretStr
    llm_model: str = Field(min_length=1)
    data_dir: Path = Path("data")

    embed_model: str = "BAAI/bge-small-en-v1.5"
    chunk_tokens: int = Field(default=400, gt=0)
    chunk_overlap: int = Field(default=60, ge=0)
    min_chunk_tokens: int = Field(default=10, ge=1)

    collection: str = "finrag_chunks"
    chunks_file: str = "chunks.jsonl"
    embed_header: bool = True

    reranker_model: str = "Xenova/ms-marco-MiniLM-L-6-v2"
    rerank_candidates: int = Field(default=30, gt=0)

    qdrant_url: str | None = None

    answer_setup: str = "dense_rerank"
    answer_context_chunks: int = Field(default=8, gt=0)
    llm_timeout_s: float = Field(default=60.0, gt=0)
    llm_max_retries: int = Field(default=5, ge=0)

    llm_rpm: int = Field(default=10, gt=0)
    llm_tpm: int = Field(default=8000, gt=0)

    judge_model: str | None = None
    judge_base_url: str | None = None
    judge_api_key: SecretStr | None = None
    judge_rpm: int = Field(default=10, gt=0)
    judge_tpm: int = Field(default=8000, gt=0)

    demo_requests_per_minute: int = Field(default=0, ge=0)
    demo_answers_per_day: int = Field(default=0, ge=0)


@lru_cache
def get_settings() -> Settings:
    """Return the application settings, built once and reused."""
    return Settings()
