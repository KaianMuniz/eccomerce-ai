from pathlib import Path

import pytest

from app.core.config import Settings


def test_environment_variables_override_dotenv_file(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    env_file = tmp_path / ".env"
    env_file.write_text(
        "APP_NAME=nome-do-arquivo\nENVIRONMENT=test\n",
        encoding="utf-8",
    )
    monkeypatch.setenv("APP_NAME", "nome-do-ambiente")
    monkeypatch.setenv("CHROMA_PERSIST_DIRECTORY", "data/test-chroma")
    monkeypatch.setenv("SQLITE_DATABASE_PATH", "data/test-conversations.db")
    monkeypatch.setenv("INGESTION_CHUNK_SIZE_CHARS", "1500")
    monkeypatch.setenv("INGESTION_CHUNK_OVERLAP_CHARS", "200")
    monkeypatch.delenv("ENVIRONMENT", raising=False)

    settings = Settings(_env_file=env_file)

    assert settings.app_name == "nome-do-ambiente"
    assert settings.environment == "test"
    assert settings.chroma_persist_directory == Path("data/test-chroma")
    assert settings.sqlite_database_path == Path("data/test-conversations.db")
    assert settings.ingestion_chunk_size_chars == 1500
    assert settings.ingestion_chunk_overlap_chars == 200


def test_generation_and_rag_limits_load_from_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("GENERATION_MODEL", "qwen-test:4b")
    monkeypatch.setenv("GENERATION_TIMEOUT_SECONDS", "240")
    monkeypatch.setenv("GENERATION_TEMPERATURE", "0.2")
    monkeypatch.setenv("GENERATION_MAX_TOKENS", "700")
    monkeypatch.setenv("ANSWER_JUDGE_MODEL", "qwen-judge:4b")
    monkeypatch.setenv("ANSWER_JUDGE_TIMEOUT_SECONDS", "210")
    monkeypatch.setenv("ANSWER_JUDGE_TEMPERATURE", "0")
    monkeypatch.setenv("ANSWER_JUDGE_MAX_TOKENS", "800")
    monkeypatch.setenv("RAG_RETRIEVAL_TOP_K", "12")
    monkeypatch.setenv("RAG_MAX_CONTEXT_CHUNKS", "6")
    monkeypatch.setenv("RAG_MAX_CONTEXT_CHARS", "9000")

    loaded = Settings(_env_file=None)

    assert loaded.generation_model == "qwen-test:4b"
    assert loaded.generation_timeout_seconds == 240
    assert loaded.generation_temperature == 0.2
    assert loaded.generation_max_tokens == 700
    assert loaded.answer_judge_model == "qwen-judge:4b"
    assert loaded.answer_judge_timeout_seconds == 210
    assert loaded.answer_judge_temperature == 0
    assert loaded.answer_judge_max_tokens == 800
    assert loaded.rag_retrieval_top_k == 12
    assert loaded.rag_max_context_chunks == 6
    assert loaded.rag_max_context_chars == 9000
