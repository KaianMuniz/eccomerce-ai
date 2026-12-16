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
from app.evaluation.hybrid import HybridRetrievalError, HybridRetriever
from app.evaluation.hybrid_sweep import evaluate_hybrid_configurations, write_hybrid_sweep
from app.evaluation.loader import (
    DEFAULT_BM25_REPORT_PATH,
    DEFAULT_CHUNKS_PATH,
    DEFAULT_COMPARISON_PATH,
    DEFAULT_DATASET_PATH,
    DEFAULT_HYBRID_REPORT_PATH,
    DEFAULT_HYBRID_SWEEP_REPORT_PATH,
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
        choices=("bm25", "vector", "hybrid"),
        default="bm25",
        help="Mecanismo de busca avaliado (padrão: bm25).",
    )
    parser.add_argument("--question", help="Executa uma consulta individual no terminal.")
    parser.add_argument("--top-k", type=int, default=5, help="Quantidade final de chunks (mínimo 5).")
    parser.add_argument(
        "--rrf-k",
        type=int,
        default=settings.hybrid_rrf_k,
        help="Constante RRF para a busca híbrida (padrão configurado: 60).",
    )
    parser.add_argument(
        "--bm25-candidate-k",
        type=int,
        default=settings.hybrid_bm25_candidate_k,
        help="Candidatos BM25 considerados pelo híbrido (padrão: 10).",
    )
    parser.add_argument(
        "--vector-candidate-k",
        type=int,
        default=settings.hybrid_vector_candidate_k,
        help="Candidatos vetoriais considerados pelo híbrido (padrão: 10).",
    )
    parser.add_argument(
        "--sweep-hybrid",
        action="store_true",
        help="Avalia a grade de parâmetros RRF sem recalcular rankings para cada combinação.",
    )
    parser.add_argument(
        "--rrf-k-values",
        nargs="+",
        type=int,
        default=[20, 60, 100],
        help="Valores exploratórios de k usados com --sweep-hybrid.",
    )
    parser.add_argument(
        "--bm25-candidate-k-values",
        nargs="+",
        type=int,
        default=[5, 10, 20],
        help="Tamanhos de candidatos BM25 para a varredura.",
    )
    parser.add_argument(
        "--vector-candidate-k-values",
        nargs="+",
        type=int,
        default=[5, 10, 20],
        help="Tamanhos de candidatos vetoriais para a varredura.",
    )
    parser.add_argument("--dataset", type=Path, default=DEFAULT_DATASET_PATH, help="Caminho do dataset JSON.")
    parser.add_argument("--chunks", type=Path, default=DEFAULT_CHUNKS_PATH, help="Caminho do JSON de chunks.")
    parser.add_argument("--output", type=Path, help="Caminho do relatório individual.")
    parser.add_argument(
        "--sweep-output",
        type=Path,
        default=DEFAULT_HYBRID_SWEEP_REPORT_PATH,
        help="Caminho do relatório da varredura de parâmetros.",
    )
    return parser


def _open_vector_retriever() -> tuple[ChromaVectorStore, OllamaEmbeddingService, ChromaVectorRetriever]:
    store = ChromaVectorStore(create=False)
    if store.count == 0:
        raise VectorIndexNotFoundError(
            "A collection vetorial está vazia. Crie-a com: python -m app.ingestion.index_vectors"
        )
    embedding_service = OllamaEmbeddingService()
    return store, embedding_service, ChromaVectorRetriever(store, embedding_service)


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
        print("Nenhum mecanismo retornou chunks.")
        return
    expected_chunks = set(matching_question.expected_chunks) if matching_question else set()
    for position, hit in enumerate(hits, start=1):
        is_expected = hit.chunk_index in expected_chunks if matching_question and matching_question.answerable else None
        expected_label = "sim" if is_expected else "não" if is_expected is False else "N/A"
        print(
            f"\n[{position}] chunk={hit.chunk_index} | seção={hit.section or 'sem seção'} | "
            f"score={hit.score:.6f}"
            f"{f' | distância={hit.distance:.4f}' if hit.distance is not None else ''} | "
            f"chunk_id={hit.chunk_id or 'N/A'} | esperado={expected_label}"
        )
        fusion = hit.metadata.get("_hybrid")
        if fusion:
            print(f"  ranks={fusion.get('ranks')} | scores de origem={fusion.get('component_scores')}")
        print(hit.content)


def _evaluate_sweep(args, dataset, chunks) -> int:
    bm25_retriever = BM25LexicalRetriever(chunks.chunks)
    _store, embedding_service, vector_retriever = _open_vector_retriever()
    try:
        results = evaluate_hybrid_configurations(
            dataset,
            chunks.chunks,
            bm25_retriever,
            vector_retriever,
            rrf_k_values=args.rrf_k_values,
            bm25_candidate_k_values=args.bm25_candidate_k_values,
            vector_candidate_k_values=args.vector_candidate_k_values,
            top_k=args.top_k,
        )
    finally:
        embedding_service.close()
    report_path = write_hybrid_sweep(results, args.sweep_output)
    best_configuration, best_report = max(
        results,
        key=lambda item: (
            item[1].metrics.recall_at_5 or 0.0,
            item[1].metrics.mrr or 0.0,
            item[1].metrics.recall_at_1 or 0.0,
            -item[0].rrf_k,
            -item[0].bm25_candidate_k,
            -item[0].vector_candidate_k,
        ),
    )
    best_primary_metrics = (
        best_report.metrics.recall_at_5,
        best_report.metrics.mrr,
        best_report.metrics.recall_at_1,
    )
    tied_count = sum(
        (
            report.metrics.recall_at_5,
            report.metrics.mrr,
            report.metrics.recall_at_1,
        )
        == best_primary_metrics
        for _configuration, report in results
    )
    print(f"Varredura concluída: {len(results)} configurações, {best_report.total_questions} perguntas por configuração.")
    print(
        f"Maior resultado observado (empate entre {tied_count} configurações): k={best_configuration.rrf_k}, "
        f"BM25={best_configuration.bm25_candidate_k}, vetorial={best_configuration.vector_candidate_k}; "
        f"Recall@5={best_report.metrics.recall_at_5:.3f}, MRR={best_report.metrics.mrr:.3f}."
    )
    print("É um resultado exploratório no dataset atual, não uma validação independente.")
    print(f"Relatório: {report_path}")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = _argument_parser()
    args = parser.parse_args(argv)
    if args.top_k < 5:
        parser.error("--top-k deve ser pelo menos 5 para calcular Recall@5 e Precision@5")
    if args.sweep_hybrid and args.retriever != "hybrid":
        parser.error("--sweep-hybrid requer --retriever hybrid")
    if args.sweep_hybrid and args.question:
        parser.error("--sweep-hybrid não pode ser combinado com --question")

    try:
        dataset = load_dataset(args.dataset)
        chunks = load_chunks(args.chunks)
        validate_inputs(dataset, chunks)

        if args.sweep_hybrid:
            return _evaluate_sweep(args, dataset, chunks)

        if args.retriever == "bm25":
            retriever = BM25LexicalRetriever(chunks.chunks)
            if args.question:
                _print_single_question(args.question, dataset, retriever, args.top_k)
                return 0
            report = evaluate_dataset(dataset, chunks.chunks, top_k=args.top_k, retriever=retriever)
            report_path = write_report(report, dataset, args.output or DEFAULT_BM25_REPORT_PATH)
        else:
            _store, embedding_service, vector_retriever = _open_vector_retriever()
            try:
                if args.retriever == "vector":
                    retriever = vector_retriever
                    if args.question:
                        _print_single_question(args.question, dataset, retriever, args.top_k)
                        return 0
                    report = evaluate_dataset(dataset, chunks.chunks, top_k=args.top_k, retriever=retriever)
                    report_path = write_report(report, dataset, args.output or DEFAULT_VECTOR_REPORT_PATH)
                elif args.question:
                    retriever = HybridRetriever(
                        BM25LexicalRetriever(chunks.chunks),
                        vector_retriever,
                        rrf_k=args.rrf_k,
                        bm25_candidate_k=args.bm25_candidate_k,
                        vector_candidate_k=args.vector_candidate_k,
                    )
                    _print_single_question(args.question, dataset, retriever, args.top_k)
                    return 0
                else:
                    bm25_retriever = BM25LexicalRetriever(chunks.chunks)
                    hybrid_retriever = HybridRetriever(
                        bm25_retriever,
                        vector_retriever,
                        rrf_k=args.rrf_k,
                        bm25_candidate_k=args.bm25_candidate_k,
                        vector_candidate_k=args.vector_candidate_k,
                    )
                    bm25_report = evaluate_dataset(
                        dataset, chunks.chunks, top_k=args.top_k, retriever=bm25_retriever
                    )
                    vector_report = evaluate_dataset(
                        dataset, chunks.chunks, top_k=args.top_k, retriever=vector_retriever
                    )
                    hybrid_report = evaluate_dataset(
                        dataset, chunks.chunks, top_k=args.top_k, retriever=hybrid_retriever
                    )
                    report_path = write_report(
                        hybrid_report, dataset, args.output or DEFAULT_HYBRID_REPORT_PATH
                    )
                    comparison_path = write_comparison(
                        bm25_report,
                        vector_report,
                        hybrid_report,
                        path=DEFAULT_COMPARISON_PATH,
                    )
                    print("Avaliações BM25, vetorial e híbrida concluídas com o mesmo dataset e top K.")
                    print(f"Relatório híbrido: {report_path}")
                    print(f"Comparação: {comparison_path}")
                    print(
                        f"Híbrido — Recall@1: {hybrid_report.metrics.recall_at_1:.3f}; "
                        f"Recall@3: {hybrid_report.metrics.recall_at_3:.3f}; "
                        f"Recall@5: {hybrid_report.metrics.recall_at_5:.3f}; "
                        f"MRR: {hybrid_report.metrics.mrr:.3f}"
                    )
                    return 0
            finally:
                embedding_service.close()
    except VectorIndexNotFoundError as exc:
        print(
            f"{exc}\nConfira se o Ollama está ativo e se o índice foi criado com "
            "`python -m app.ingestion.index_vectors`.",
            file=sys.stderr,
        )
        return 2
    except EmbeddingModelNotFoundError as exc:
        print(f"{exc}\nComando: ollama pull {settings.embedding_model}", file=sys.stderr)
        return 2
    except EmbeddingConnectionError as exc:
        print(f"{exc}\nInicie o serviço local do Ollama e tente novamente.", file=sys.stderr)
        return 2
    except (EvaluationInputError, EmbeddingError, HybridRetrievalError, VectorIndexError, OSError, ValueError) as exc:
        print(f"Erro na avaliação: {exc}", file=sys.stderr)
        return 2

    print(f"Avaliação concluída para {report.total_questions} perguntas.")
    print(f"Perguntas respondíveis: {report.answerable_question_count}")
    print(f"Perguntas sem resposta documental: {report.unanswerable_question_count}")
    print(f"Recall@1: {report.metrics.recall_at_1:.3f}; Recall@3: {report.metrics.recall_at_3:.3f}; Recall@5: {report.metrics.recall_at_5:.3f}")
    print(f"MRR: {report.metrics.mrr:.3f}")
    print(f"Relatório: {report_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
