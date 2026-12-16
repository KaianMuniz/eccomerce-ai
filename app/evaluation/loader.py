from __future__ import annotations

import json
from pathlib import Path
from typing import TypeVar

from pydantic import BaseModel, ValidationError

from app.core.config import PROJECT_ROOT
from app.evaluation.schemas import ChunkCollection, QADataset

DEFAULT_DATASET_PATH = PROJECT_ROOT / "tests" / "fixtures" / "policy_qa_dataset.json"
DEFAULT_CHUNKS_PATH = PROJECT_ROOT / "data" / "processed" / "policy_chunks.json"
DEFAULT_REPORT_PATH = PROJECT_ROOT / "docs" / "retrieval_evaluation.md"
DEFAULT_BM25_REPORT_PATH = PROJECT_ROOT / "docs" / "retrieval_evaluation_bm25.md"
DEFAULT_VECTOR_REPORT_PATH = PROJECT_ROOT / "docs" / "retrieval_evaluation_vector.md"
DEFAULT_HYBRID_REPORT_PATH = PROJECT_ROOT / "docs" / "retrieval_evaluation_hybrid.md"
DEFAULT_COMPARISON_PATH = PROJECT_ROOT / "docs" / "retrieval_comparison.md"
DEFAULT_HYBRID_SWEEP_REPORT_PATH = PROJECT_ROOT / "docs" / "retrieval_hybrid_sweep.md"

ModelT = TypeVar("ModelT", bound=BaseModel)


class EvaluationInputError(ValueError):
    """Entrada ausente, inválida ou incompatível para avaliação."""


def _load_model(path: str | Path, model_type: type[ModelT]) -> ModelT:
    selected_path = Path(path).expanduser()
    if not selected_path.is_absolute():
        selected_path = PROJECT_ROOT / selected_path
    try:
        raw = json.loads(selected_path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise EvaluationInputError(f"Arquivo de avaliação não encontrado: {selected_path}") from exc
    except (OSError, UnicodeError) as exc:
        raise EvaluationInputError(f"Não foi possível ler {selected_path}: {exc}") from exc
    except json.JSONDecodeError as exc:
        raise EvaluationInputError(f"JSON inválido em {selected_path}: {exc}") from exc

    try:
        return model_type.model_validate(raw)
    except ValidationError as exc:
        raise EvaluationInputError(f"Dados inválidos em {selected_path}: {exc}") from exc


def load_dataset(path: str | Path = DEFAULT_DATASET_PATH) -> QADataset:
    return _load_model(path, QADataset)


def load_chunks(path: str | Path = DEFAULT_CHUNKS_PATH) -> ChunkCollection:
    return _load_model(path, ChunkCollection)


def validate_inputs(dataset: QADataset, chunks: ChunkCollection) -> None:
    if dataset.source != chunks.source:
        raise EvaluationInputError(
            "A fonte do dataset não corresponde à fonte dos chunks: "
            f"dataset={dataset.source!r}, chunks={chunks.source!r}"
        )
    known_indexes = {chunk.chunk_index for chunk in chunks.chunks}
    chunks_by_index = {chunk.chunk_index: chunk for chunk in chunks.chunks}
    for question in dataset.questions:
        if question.expected_source != dataset.source:
            raise EvaluationInputError(
                f"Pergunta {question.id!r} aponta para uma fonte diferente do dataset"
            )
        missing = set(question.expected_chunks) - known_indexes
        if missing:
            raise EvaluationInputError(
                f"Pergunta {question.id!r} referencia chunks inexistentes: {sorted(missing)}"
            )
        expected_sections = set((question.expected_section or "").split("; "))
        for chunk_index in question.expected_chunks:
            chunk = chunks_by_index[chunk_index]
            if chunk.section not in expected_sections:
                raise EvaluationInputError(
                    f"Chunk {chunk_index} da pergunta {question.id!r} não pertence à seção esperada"
                )
