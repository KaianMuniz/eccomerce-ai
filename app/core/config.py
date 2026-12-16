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
