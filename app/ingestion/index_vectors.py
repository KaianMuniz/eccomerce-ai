from __future__ import annotations

import argparse
import sys
from pathlib import Path

from app.core.config import settings
from app.embeddings.exceptions import EmbeddingConnectionError, EmbeddingError
from app.embeddings.ollama import OllamaEmbeddingService
from app.evaluation.loader import DEFAULT_CHUNKS_PATH, EvaluationInputError, load_chunks
from app.rag.exceptions import VectorIndexError
from app.rag.indexing import VectorIndexService
from app.rag.vector_store import ChromaVectorStore


def _argument_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Cria ou atualiza o índice vetorial dos chunks processados.")
    parser.add_argument("--chunks", type=Path, default=DEFAULT_CHUNKS_PATH, help="JSON de chunks da ingestão.")
    parser.add_argument(
        "--rebuild",
        action="store_true",
        help="Reconstrói integralmente a collection vetorial configurada.",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = _argument_parser().parse_args(argv)
    try:
        chunk_file = load_chunks(args.chunks)
        store = ChromaVectorStore(allow_rebuild=args.rebuild)
        with OllamaEmbeddingService() as embedding_service:
            summary = VectorIndexService(
                store,
                embedding_service,
                batch_size=settings.embedding_batch_size,
            ).index(chunk_file, rebuild=args.rebuild)
    except EmbeddingConnectionError as exc:
        print(
            f"{exc}\nInstale/inicie o Ollama e depois execute: ollama pull {settings.embedding_model}",
            file=sys.stderr,
        )
        return 2
    except (EvaluationInputError, EmbeddingError, VectorIndexError, OSError, ValueError) as exc:
        print(f"Falha na indexação vetorial: {exc}", file=sys.stderr)
        return 2

    print(f"Fonte: {summary.source}")
    print(f"Modelo: {summary.embedding_model}; dimensão: {summary.embedding_dimension}")
    print(f"Chunks processados: {summary.processed_count}")
    print(f"Adicionados: {summary.added_count}; atualizados: {summary.updated_count}; ignorados: {summary.ignored_count}; removidos: {summary.removed_count}")
    print(f"Vetores na collection: {summary.total_count}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
