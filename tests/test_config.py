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
