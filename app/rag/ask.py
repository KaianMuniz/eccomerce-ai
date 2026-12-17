from __future__ import annotations

import argparse
import logging
import sys

from app.rag.factory import create_default_pipeline

logger = logging.getLogger(__name__)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Responde uma pergunta com o pipeline RAG local.")
    parser.add_argument("--question", required=True, help="Pergunta em português para as políticas.")
    args = parser.parse_args(argv)

    try:
        with create_default_pipeline() as pipeline:
            result = pipeline.answer(args.question)
    except Exception as exc:
        logger.error("A execução do pipeline RAG falhou (%s)", type(exc).__name__)
        print(
            "Não foi possível responder agora. Verifique o Ollama, os modelos configurados, "
            "os chunks processados e o índice vetorial.",
            file=sys.stderr,
        )
        return 2

    print(result.model_dump_json(indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
