import argparse
import sys
from pathlib import Path

from app.core.config import PROJECT_ROOT, settings
from app.ingestion.chunking import ChunkingConfig
from app.ingestion.exceptions import IngestionError
from app.ingestion.pipeline import DEFAULT_OUTPUT, DEFAULT_SOURCE, ingest_document, write_result_json


def _workspace_path(path: Path) -> Path:
    resolved = path if path.is_absolute() else PROJECT_ROOT / path
    resolved = resolved.resolve()
    try:
        resolved.relative_to(PROJECT_ROOT.resolve())
    except ValueError as exc:
        raise ValueError("O caminho precisa ficar dentro do workspace") from exc
    return resolved


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Extrai e divide um documento DOCX em chunks JSON.")
    parser.add_argument(
        "source",
        nargs="?",
        type=Path,
        default=DEFAULT_SOURCE,
        help="DOCX de entrada (padrão: documents/Politicas_EcommerceKM_Completas.docx)",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=DEFAULT_OUTPUT,
        help="JSON de saída dentro do workspace (padrão: data/processed/policy_chunks.json)",
    )
    parser.add_argument(
        "--chunk-size",
        type=int,
        default=settings.ingestion_chunk_size_chars,
        help="Tamanho máximo do chunk em caracteres",
    )
    parser.add_argument(
        "--overlap",
        type=int,
        default=settings.ingestion_chunk_overlap_chars,
        help="Sobreposição alvo em caracteres",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        source = _workspace_path(args.source)
        output = _workspace_path(args.output)
        config = ChunkingConfig(
            chunk_size_chars=args.chunk_size,
            overlap_chars=args.overlap,
        )
        result = ingest_document(source, config)
        written_path = write_result_json(result, output)
    except (IngestionError, OSError, ValueError) as exc:
        print(f"Falha na ingestão: {exc}", file=sys.stderr)
        return 1

    print(
        f"Ingestão concluída: {result.chunk_count} chunks de {result.source} "
        f"salvos em {written_path.relative_to(PROJECT_ROOT)}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
