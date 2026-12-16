from __future__ import annotations

import argparse
import sys
from pathlib import Path

from app.core.config import settings
from app.embeddings.exceptions import (
    EmbeddingConnectionError,
    EmbeddingError,
    EmbeddingModelNotFoundError,
)
from app.embeddings.ollama import OllamaEmbeddingService
from app.evaluation.comparison import write_comparison
from app.evaluation.evaluate import evaluate_dataset, find_matching_dataset_question
from app.evaluation.loader import (
    DEFAULT_BM25_REPORT_PATH,
    DEFAULT_CHUNKS_PATH,
    DEFAULT_COMPARISON_PATH,
    DEFAULT_DATASET_PATH,
    DEFAULT_VECTOR_REPORT_PATH,
    EvaluationInputError,
    load_chunks,
    load_dataset,
    validate_inputs,
)
from app.evaluation.report import write_report
from app.evaluation.retrieval import BM25LexicalRetriever
from app.rag.exceptions import VectorIndexError, VectorIndexNotFoundError
from app.rag.vector_retriever import ChromaVectorRetriever
from app.rag.vector_store import ChromaVectorStore


def _argument_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Avalia a recuperação dos chunks de ingestão.")
    parser.add_argument(
        "--retriever",
        choices=("bm25", "vector"),
        default="bm25",
        help="Mecanismo de busca usado na avaliação (padrão: bm25).",
    )
    parser.add_argument("--question", help="Executa uma consulta lexical individual no terminal.")
    parser.add_argument("--top-k", type=int, default=5, help="Quantidade de chunks por busca (mínimo 5).")
    parser.add_argument("--dataset", type=Path, default=DEFAULT_DATASET_PATH, help="Caminho do dataset JSON.")
    parser.add_argument("--chunks", type=Path, default=DEFAULT_CHUNKS_PATH, help="Caminho do JSON de chunks da ingestão.")
    parser.add_argument("--output", type=Path, help="Caminho do relatório Markdown.")
    return parser


def _print_single_question(question_text: str, dataset, retriever, top_k: int) -> None:
    matching_question = find_matching_dataset_question(dataset, question_text)
    hits = retriever.search(question_text, top_k=top_k)
    print(f"Pergunta: {question_text}")
    print(f"Estratégia: {getattr(retriever, 'strategy_description', 'Retriever configurado')}")
    if matching_question:
        expected = ", ".join(map(str, matching_question.expected_chunks)) or "nenhum (não respondível no dataset)"
        print(f"Correspondência no dataset: {matching_question.id}; respondível: {'sim' if matching_question.answerable else 'não'}")
        print(f"Chunks esperados: {expected}")
    else:
        print("Correspondência no dataset: não; métricas de relevância não disponíveis")

    if not hits:
        print("Nenhum chunk com pontuação lexical positiva.")
        return
    expected_chunks = set(matching_question.expected_chunks) if matching_question else set()
    for position, hit in enumerate(hits, start=1):
        is_expected = hit.chunk_index in expected_chunks if matching_question and matching_question.answerable else None
        expected_label = "sim" if is_expected else "não" if is_expected is False else "N/A"
        print(
            f"\n[{position}] chunk={hit.chunk_index} | seção={hit.section or 'sem seção'} | "
            f"score={hit.score:.4f}"
            f"{f' | distância={hit.distance:.4f}' if hit.distance is not None else ''} | "
            f"chunk_id={hit.chunk_id or 'N/A'} | esperado={expected_label}"
        )
        print(hit.content)


def main(argv: list[str] | None = None) -> int:
    args = _argument_parser().parse_args(argv)
    if args.top_k < 5:
        _argument_parser().error("--top-k deve ser pelo menos 5 para calcular Recall@5 e Precision@5")

    try:
        dataset = load_dataset(args.dataset)
        chunks = load_chunks(args.chunks)
        validate_inputs(dataset, chunks)
        if args.question:
            if args.retriever == "bm25":
                retriever = BM25LexicalRetriever(chunks.chunks)
                _print_single_question(args.question, dataset, retriever, args.top_k)
            else:
                store = ChromaVectorStore(create=False)
                with OllamaEmbeddingService() as embedding_service:
                    retriever = ChromaVectorRetriever(store, embedding_service)
                    _print_single_question(args.question, dataset, retriever, args.top_k)
            return 0

        if args.retriever == "bm25":
            retriever = BM25LexicalRetriever(chunks.chunks)
            report = evaluate_dataset(dataset, chunks.chunks, top_k=args.top_k, retriever=retriever)
            report_path = write_report(report, dataset, args.output or DEFAULT_BM25_REPORT_PATH)
            write_comparison(
                report,
                None,
                vector_status=(
                    "Busca vetorial ainda não executada. Indexe os chunks e depois rode "
                    "`python -m app.evaluation.run --retriever vector`."
                ),
                path=DEFAULT_COMPARISON_PATH,
            )
        else:
            store = ChromaVectorStore(create=False)
            if store.count == 0:
                raise VectorIndexNotFoundError(
                    "A collection vetorial está vazia. Crie-a com: python -m app.ingestion.index_vectors"
                )
            with OllamaEmbeddingService() as embedding_service:
                retriever = ChromaVectorRetriever(store, embedding_service)
                report = evaluate_dataset(dataset, chunks.chunks, top_k=args.top_k, retriever=retriever)
            report_path = write_report(report, dataset, args.output or DEFAULT_VECTOR_REPORT_PATH)

            bm25_retriever = BM25LexicalRetriever(chunks.chunks)
            bm25_report = evaluate_dataset(
                dataset, chunks.chunks, top_k=args.top_k, retriever=bm25_retriever
            )
            write_report(bm25_report, dataset, DEFAULT_BM25_REPORT_PATH)
            write_comparison(bm25_report, report, path=DEFAULT_COMPARISON_PATH)
    except VectorIndexNotFoundError as exc:
        print(
            f"{exc}\nInstale/inicie o Ollama, obtenha o modelo com "
            f"`ollama pull {settings.embedding_model}` e crie o índice com "
            "`python -m app.ingestion.index_vectors`.",
            file=sys.stderr,
        )
        return 2
    except EmbeddingModelNotFoundError as exc:
        print(f"{exc}\nComando: ollama pull {settings.embedding_model}", file=sys.stderr)
        return 2
    except EmbeddingConnectionError as exc:
        print(
            f"{exc}\nInstale e inicie o Ollama para habilitar a busca vetorial; "
            f"depois confirme o modelo com `ollama list` e execute `ollama pull {settings.embedding_model}` se faltar.",
            file=sys.stderr,
        )
        return 2
    except (EvaluationInputError, EmbeddingError, VectorIndexError, OSError, ValueError) as exc:
        print(f"Erro na avaliação: {exc}", file=sys.stderr)
        return 2

    print(f"Avaliação concluída para {report.total_questions} perguntas.")
    print(f"Perguntas respondíveis: {report.answerable_question_count}")
    print(f"Perguntas sem resposta documental: {report.unanswerable_question_count}")
    print(f"Recall@1: {report.metrics.recall_at_1:.3f}; Recall@3: {report.metrics.recall_at_3:.3f}; Recall@5: {report.metrics.recall_at_5:.3f}")
    print(f"MRR: {report.metrics.mrr:.3f}")
    print(f"Relatório: {report_path}")
    if args.retriever == "bm25":
        print(f"Comparação: {DEFAULT_COMPARISON_PATH}")
    else:
        print(f"Relatório BM25: {DEFAULT_BM25_REPORT_PATH}")
        print(f"Comparação: {DEFAULT_COMPARISON_PATH}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
