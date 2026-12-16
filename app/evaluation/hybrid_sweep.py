from __future__ import annotations

from dataclasses import dataclass
from itertools import product
from pathlib import Path
from typing import Sequence

from app.core.config import PROJECT_ROOT
from app.evaluation.evaluate import evaluate_dataset
from app.evaluation.hybrid import HybridRetriever
from app.evaluation.retrieval import Retriever
from app.evaluation.schemas import ChunkRecord, EvaluationReport, QADataset, RetrievedChunk


def _format_metric(value: float | None) -> str:
    return "N/A" if value is None else f"{value:.3f}"


@dataclass(frozen=True)
class HybridConfiguration:
    rrf_k: int
    bm25_candidate_k: int
    vector_candidate_k: int

    def __post_init__(self) -> None:
        if self.rrf_k < 1:
            raise ValueError("Cada valor de rrf_k precisa ser pelo menos 1")
        if self.bm25_candidate_k < 1 or self.vector_candidate_k < 1:
            raise ValueError("Cada quantidade de candidatos precisa ser maior que zero")


class _CachedRankings:
    def __init__(self, rankings: dict[str, list[RetrievedChunk]], name: str) -> None:
        self._rankings = rankings
        self.strategy_description = f"Rankings em cache de {name} para varredura RRF"

    def search(self, query: str, top_k: int = 5) -> list[RetrievedChunk]:
        try:
            return self._rankings[query][:top_k]
        except KeyError as exc:
            raise ValueError("A varredura recebeu uma pergunta que não foi pré-calculada") from exc


def _positive_unique(values: Sequence[int], label: str) -> list[int]:
    unique = sorted(set(values))
    if not unique or any(value < 1 for value in unique):
        raise ValueError(f"A lista {label} precisa conter inteiros positivos")
    return unique


def evaluate_hybrid_configurations(
    dataset: QADataset,
    chunks: Sequence[ChunkRecord],
    bm25_retriever: Retriever,
    vector_retriever: Retriever,
    *,
    rrf_k_values: Sequence[int],
    bm25_candidate_k_values: Sequence[int],
    vector_candidate_k_values: Sequence[int],
    top_k: int = 5,
) -> list[tuple[HybridConfiguration, EvaluationReport]]:
    """Avalia uma grade RRF; BM25 e vetores são consultados uma vez por pergunta."""
    if top_k < 5:
        raise ValueError("top_k precisa ser pelo menos 5 para calcular Recall@5 e Precision@5")
    rrf_values = _positive_unique(rrf_k_values, "rrf_k_values")
    bm25_values = _positive_unique(bm25_candidate_k_values, "bm25_candidate_k_values")
    vector_values = _positive_unique(vector_candidate_k_values, "vector_candidate_k_values")

    max_bm25 = max(bm25_values)
    max_vector = max(vector_values)
    bm25_rankings: dict[str, list[RetrievedChunk]] = {}
    vector_rankings: dict[str, list[RetrievedChunk]] = {}
    for question in dataset.questions:
        bm25_rankings[question.question] = bm25_retriever.search(question.question, top_k=max_bm25)
        vector_rankings[question.question] = vector_retriever.search(question.question, top_k=max_vector)

    configurations = [
        HybridConfiguration(rrf_k, bm25_k, vector_k)
        for rrf_k, bm25_k, vector_k in product(rrf_values, bm25_values, vector_values)
    ]
    results: list[tuple[HybridConfiguration, EvaluationReport]] = []
    for configuration in configurations:
        retriever = HybridRetriever(
            _CachedRankings(bm25_rankings, "BM25"),
            _CachedRankings(vector_rankings, "vetorial"),
            rrf_k=configuration.rrf_k,
            bm25_candidate_k=configuration.bm25_candidate_k,
            vector_candidate_k=configuration.vector_candidate_k,
        )
        report = evaluate_dataset(dataset, chunks, top_k=top_k, retriever=retriever)
        results.append((configuration, report))
    return results


def render_hybrid_sweep(
    results: Sequence[tuple[HybridConfiguration, EvaluationReport]],
) -> str:
    if not results:
        raise ValueError("A varredura precisa conter ao menos uma configuração")
    ranked = sorted(
        results,
        key=lambda item: (
            -(item[1].metrics.recall_at_5 or 0.0),
            -(item[1].metrics.mrr or 0.0),
            -(item[1].metrics.recall_at_1 or 0.0),
            item[0].rrf_k,
            item[0].bm25_candidate_k,
            item[0].vector_candidate_k,
        ),
    )
    best_configuration, best_report = ranked[0]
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
        for _configuration, report in ranked
    )
    lines = [
        "# Varredura de parâmetros da busca híbrida",
        "",
        f"- Executado em: `{best_report.generated_at}`",
        f"- Dataset: `{best_report.dataset_source}` ({best_report.total_questions} perguntas)",
        f"- Chunks: {best_report.chunk_count}; K final: {best_report.top_k}",
        f"- Configurações testadas: {len(ranked)}",
        "- Rankings BM25 e vetoriais foram calculados uma vez por pergunta e reutilizados em todas as combinações.",
        "",
        "As configurações abaixo são exploratórias: escolher parâmetros pela maior métrica neste mesmo conjunto "
        "de 40 perguntas pode causar overfitting. Valide qualquer escolha em perguntas novas antes de adotá-la.",
        "",
        "A ordenação usa Recall@5, depois MRR e Recall@1; ela serve para inspecionar a grade, não como seleção "
        "automática de parâmetros de produção.",
        "",
        "| # | RRF k | Candidatos BM25 | Candidatos vetoriais | Recall@1 | Recall@3 | Recall@5 | Precision@1 | Precision@3 | Precision@5 | MRR | Todos os esperados no top 5 |",
        "|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for position, (configuration, report) in enumerate(ranked, start=1):
        metrics = report.metrics
        lines.append(
            f"| {position} | {configuration.rrf_k} | {configuration.bm25_candidate_k} | "
            f"{configuration.vector_candidate_k} | {_format_metric(metrics.recall_at_1)} | "
            f"{_format_metric(metrics.recall_at_3)} | {_format_metric(metrics.recall_at_5)} | "
            f"{_format_metric(metrics.precision_at_1)} | {_format_metric(metrics.precision_at_3)} | "
            f"{_format_metric(metrics.precision_at_5)} | {_format_metric(metrics.mrr)} | "
            f"{metrics.all_expected_found_at_5}/{metrics.question_count} |"
        )
    lines.extend(
        [
            "",
            "## Maior resultado observado nesta grade",
            "",
            f"{tied_count} configuração(ões) empataram em Recall@5, MRR e Recall@1; a primeira linha é apenas "
            "a ordem determinística da tabela, não um vencedor único.",
            f"RRF k={best_configuration.rrf_k}, candidatos BM25={best_configuration.bm25_candidate_k}, "
            f"candidatos vetoriais={best_configuration.vector_candidate_k}: Recall@1 "
            f"{_format_metric(best_report.metrics.recall_at_1)}, Recall@5 "
            f"{_format_metric(best_report.metrics.recall_at_5)}, MRR "
            f"{_format_metric(best_report.metrics.mrr)}. Este resultado não é uma estimativa independente; "
            "não foi usado para alterar o dataset.",
            "",
        ]
    )
    return "\n".join(lines)


def write_hybrid_sweep(
    results: Sequence[tuple[HybridConfiguration, EvaluationReport]],
    path: str | Path,
) -> Path:
    output = Path(path).expanduser()
    if not output.is_absolute():
        output = PROJECT_ROOT / output
    output = output.resolve()
    try:
        output.relative_to(PROJECT_ROOT.resolve())
    except ValueError as exc:
        raise ValueError("O relatório da varredura precisa ser salvo dentro do workspace") from exc
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(render_hybrid_sweep(results), encoding="utf-8")
    return output
