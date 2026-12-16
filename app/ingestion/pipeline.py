import json
import os
from pathlib import Path

from app.core.config import PROJECT_ROOT, settings
from app.ingestion.chunking import ChunkingConfig, IngestionResult, chunk_document
from app.ingestion.exceptions import EmptyDocumentError, UnsupportedDocumentTypeError
from app.ingestion.normalization import normalize_document
from app.ingestion.readers.base import DocumentReader
from app.ingestion.readers.docx_reader import DocxReader
from app.ingestion.types import ExtractedDocument

DEFAULT_SOURCE = PROJECT_ROOT / "documents" / "Politicas_EcommerceKM_Completas.docx"
DEFAULT_OUTPUT = PROJECT_ROOT / "data" / "processed" / "policy_chunks.json"


def reader_for(path: Path) -> DocumentReader:
    if path.suffix.casefold() == ".docx":
        return DocxReader()
    raise UnsupportedDocumentTypeError(
        f"Formato {path.suffix or '(sem extensão)'} não suportado; nesta etapa use DOCX"
    )


def ingest_document(
    path: str | Path = DEFAULT_SOURCE,
    config: ChunkingConfig | None = None,
) -> IngestionResult:
    source_path = Path(path)
    document: ExtractedDocument = reader_for(source_path).read(source_path)
    normalized = normalize_document(document)
    selected_config = config or ChunkingConfig(
        chunk_size_chars=settings.ingestion_chunk_size_chars,
        overlap_chars=settings.ingestion_chunk_overlap_chars,
    )
    chunks = chunk_document(normalized, selected_config)
    if not chunks:
        raise EmptyDocumentError(f"Nenhum chunk foi produzido: {source_path.name}")
    return IngestionResult(
        source=normalized.source,
        document_type=normalized.document_type,
        chunk_count=len(chunks),
        chunk_size_chars=selected_config.chunk_size_chars,
        overlap_chars=selected_config.overlap_chars,
        chunks=chunks,
    )


def write_result_json(result: IngestionResult, output_path: str | Path = DEFAULT_OUTPUT) -> Path:
    path = Path(output_path).expanduser()
    if not path.is_absolute():
        path = PROJECT_ROOT / path
    path = path.resolve()
    root = PROJECT_ROOT.resolve()
    if path.suffix.casefold() != ".json":
        raise ValueError("O arquivo de saída precisa ter extensão .json")
    try:
        path.relative_to(root)
    except ValueError as exc:
        raise ValueError("O arquivo JSON de saída precisa ficar dentro do workspace") from exc

    path.parent.mkdir(parents=True, exist_ok=True)
    temporary_path = path.with_suffix(path.suffix + ".tmp")
    payload = json.dumps(result.model_dump(mode="json"), ensure_ascii=False, indent=2) + "\n"
    try:
        temporary_path.write_text(payload, encoding="utf-8")
        os.replace(temporary_path, path)
    finally:
        temporary_path.unlink(missing_ok=True)
    return path
