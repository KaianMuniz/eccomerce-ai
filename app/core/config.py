from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    app_name: str = "eccomerce-ai"
    environment: str = "development"
    chroma_persist_directory: Path = PROJECT_ROOT / "data" / "chroma"
    sqlite_database_path: Path = PROJECT_ROOT / "data" / "conversations.db"
    ingestion_chunk_size_chars: int = 1200
    ingestion_chunk_overlap_chars: int = 180
    ollama_base_url: str = "http://localhost:11434"
    embedding_model: str = "qwen3-embedding:0.6b"
    ollama_timeout_seconds: float = Field(default=120.0, gt=0)
    embedding_batch_size: int = Field(default=16, gt=0)
    generation_model: str = "qwen3.5:4b"
    generation_timeout_seconds: float = Field(default=180.0, gt=0)
    generation_temperature: float = Field(default=0.1, ge=0, le=2)
    generation_max_tokens: int = Field(default=512, gt=0)
    answer_judge_model: str = "qwen3.5:4b"
    answer_judge_timeout_seconds: float = Field(default=180.0, gt=0)
    answer_judge_temperature: float = Field(default=0.0, ge=0, le=2)
    answer_judge_max_tokens: int = Field(default=700, gt=0)
    rag_retrieval_top_k: int = Field(default=10, gt=0)
    rag_max_context_chunks: int = Field(default=5, gt=0)
    rag_max_context_chars: int = Field(default=10000, gt=0)
    chroma_collection_name: str = "eccomercekm_policy_chunks"
    hybrid_rrf_k: int = Field(default=60, ge=1)
    hybrid_bm25_candidate_k: int = Field(default=10, ge=1)
    hybrid_vector_candidate_k: int = Field(default=10, ge=1)

    model_config = SettingsConfigDict(
        env_file=PROJECT_ROOT / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


settings = Settings()
