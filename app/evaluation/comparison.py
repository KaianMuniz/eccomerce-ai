from __future__ import annotations

from collections import defaultdict
from pathlib import Path
from typing import Iterable

from app.core.config import PROJECT_ROOT
from app.evaluation.schemas import EvaluationReport, QuestionResult


def _metric_value(value: float | None) -> str:
    return "N/A" if value is None else f"{value:.3f}"


def _metric_row(name: str, report: EvaluationReport | None) -> str:
    if report is None:
        return f"| {name} | N/A | N/A | N/A | N/A | N/A | N/A | N/A | N/A | N/A | N/A |"
    metrics = report.metrics
    return (
        f"| {name} | {report.answerable_question_count} | {_metric_value(metrics.recall_at_1)} | "
        f"{_metric_value(metrics.recall_at_3)} | {_metric_value(metrics.recall_at_5)} | "
        f"{_metric_value(metrics.precision_at_1)} | {_metric_value(metrics.precision_at_3)} | "
        f"{_metric_value(metrics.precision_at_5)} | {_metric_value(metrics.mrr)} | "
        f"{metrics.at_least_one_expected_found_at_5}/{metrics.question_count} | "
        f"{metrics.all_expected_found_at_5}/{metrics.question_count} |"
    )


def _best_label(reports: dict[str, EvaluationReport | None], metric: str) -> str:
    values = {
        name: getattr(report.metrics, metric)
        for name, report in reports.items()
        if report is not None and getattr(report.metrics, metric) is not None
    }
    if not values:
        return "N/A"
    best = max(values.values())
    winners = [name for name, value in values.items() if value == best]
    label = ", ".join(winners)
    if len(winners) > 1:
        label += " (empate)"
    return f"{label}: {best:.3f}"


def _validate_reports(reports: Iterable[EvaluationReport | None]) -> None:
    available = [report for report in reports if report is not None]
    if not available:
        raise ValueError("É necessário ao menos um relatório para comparar")
    baseline = available[0]
    baseline_questions = [
        (item.id, item.question, item.answerable, item.expected_chunks)
        for item in baseline.question_results
    ]
    for report in available[1:]:
        current_questions = [
            (item.id, item.question, item.answerable, item.expected_chunks)
            for item in report.question_results
        ]
        if (
            report.dataset_source != baseline.dataset_source
            or report.total_questions != baseline.total_questions
            or report.chunk_count != baseline.chunk_count
            or report.top_k != baseline.top_k
            or current_questions != baseline_questions
        ):
            raise ValueError("As execuções comparadas precisam usar o mesmo dataset, chunks e top_k")


def _status(candidate: QuestionResult, baseline: QuestionResult) -> str:
    candidate_values = (
        candidate.metrics.recall_at_5 or 0.0,
        candidate.metrics.reciprocal_rank or 0.0,
    )
    baseline_values = (
        baseline.metrics.recall_at_5 or 0.0,
        baseline.metrics.reciprocal_rank or 0.0,
    )
    improved = any(left > right for left, right in zip(candidate_values, baseline_values, strict=True))
    regressed = any(left < right for left, right in zip(candidate_values, baseline_values, strict=True))
    if improved and regressed:
        return "misto"
    if improved:
        return "melhor"
    if regressed:
        return "pior"
    return "igual"


def _rank_map(report: EvaluationReport) -> dict[str, QuestionResult]:
    return {result.id: result for result in report.question_results}


def _section_rows(
    bm25: EvaluationReport,
    vector: EvaluationReport,
    hybrid: EvaluationReport,
) -> list[str]:
    reports = {"BM25": bm25, "Vetorial": vector, "Híbrido": hybrid}
    grouped: dict[str, dict[str, list[QuestionResult]]] = defaultdict(lambda: defaultdict(list))
    for result in hybrid.question_results:
        if not result.answerable:
            continue
        section = result.expected_section or "Sem seção"
        for label, report in reports.items():
            by_id = _rank_map(report)
            grouped[section][label].append(by_id[result.id])

    rows: list[str] = []
    for section, mechanisms in sorted(grouped.items()):
        count = len(mechanisms["Híbrido"])
        means = {
            name: sum(result.metrics.recall_at_5 or 0.0 for result in entries) / len(entries)
            for name, entries in mechanisms.items()
        }
        highest = max(means.values())
        winners = ", ".join(name for name, value in means.items() if value == highest)
        display_section = section.replace("|", "\\|")
        rows.append(
            f"| {display_section} | {count} | {means['BM25']:.3f} | "
            f"{means['Vetorial']:.3f} | {means['Híbrido']:.3f} | {winners} |"
        )
    return rows


def render_comparison(
    bm25: EvaluationReport,
    vector: EvaluationReport | None,
    hybrid: EvaluationReport | None = None,
    *,
    vector_status: str | None = None,
    hybrid_status: str | None = None,
) -> str:
    _validate_reports((bm25, vector, hybrid))
    reports = {"BM25 lexical": bm25, "Busca vetorial": vector, "Busca híbrida": hybrid}
    lines = [
        "# Comparação de mecanismos de recuperação",
        "",
        f"- Dataset: `{bm25.dataset_source}` ({bm25.total_questions} perguntas)",
        f"- Chunks: {bm25.chunk_count}; top K: {bm25.top_k}",
        f"- BM25 executado em: `{bm25.generated_at}`",
        f"- Vetorial executado em: `{vector.generated_at}`" if vector else "- Vetorial: não avaliada nesta execução",
        f"- Híbrido executado em: `{hybrid.generated_at}`" if hybrid else "- Híbrido: não avaliada nesta execução",
        "",
        "Métricas de ranking são calculadas somente para perguntas respondíveis. As perguntas sem resposta "
        "documental ficam fora dessas métricas e são apresentadas separadamente. As execuções comparadas "
        "usam o mesmo dataset, chunks e top K.",
        "",
        "| Retriever | Respondíveis | Recall@1 | Recall@3 | Recall@5 | Precision@1 | Precision@3 | Precision@5 | MRR | ≥1 esperado no top 5 | Todos esperados no top 5 |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
        _metric_row("BM25 lexical", bm25),
        _metric_row("ChromaDB + Ollama", vector),
        _metric_row("RRF (BM25 + ChromaDB)", hybrid),
        "",
    ]

    if vector is None:
        lines.extend(
            [
                f"**Status vetorial:** {vector_status or 'não avaliada'}.",
                "",
            ]
        )
    if hybrid is None:
        lines.extend([f"**Status híbrido:** {hybrid_status or 'não avaliada'}.", ""])

    if vector is not None and hybrid is not None:
        lines.extend(
            [
                "## Melhores resultados gerais",
                "",
                f"- Melhor Recall@1: {_best_label(reports, 'recall_at_1')}",
                f"- Melhor Recall@5: {_best_label(reports, 'recall_at_5')}",
                f"- Melhor MRR: {_best_label(reports, 'mrr')}",
                "",
                "## Perguntas com múltiplos chunks esperados",
                "",
                "| Retriever | N | Recall@1 | Recall@3 | Recall@5 | MRR | Todos os chunks no top 5 |",
                "|---|---:|---:|---:|---:|---:|---:|",
            ]
        )
        for label, report in reports.items():
            assert report is not None
            metrics = report.multiple_chunk_metrics
            lines.append(
                f"| {label} | {metrics.question_count} | {_metric_value(metrics.recall_at_1)} | "
                f"{_metric_value(metrics.recall_at_3)} | {_metric_value(metrics.recall_at_5)} | "
                f"{_metric_value(metrics.mrr)} | {metrics.all_expected_found_at_5} |"
            )

        bm25_by_id = _rank_map(bm25)
        vector_by_id = _rank_map(vector)
        hybrid_by_id = _rank_map(hybrid)
        answerable_ids = [
            result.id for result in hybrid.question_results if result.answerable
        ]
        improved_both: list[str] = []
        worse_both: list[str] = []
        improved_vs_bm25: list[str] = []
        worse_vs_bm25: list[str] = []
        mixed_vs_bm25: list[str] = []
        improved_vs_vector: list[str] = []
        worse_vs_vector: list[str] = []
        mixed_vs_vector: list[str] = []
        resolved_previous: list[str] = []
        unresolved_previous: list[str] = []
        lines.extend(
            [
                "",
                "## Perguntas que melhoraram ou pioraram com o híbrido",
                "",
                "A comparação individual considera Recall@5 e MRR: melhor/pior significa dominância nos dois "
                "indicadores ou melhora/piora em um com empate no outro; `misto` indica trade-off.",
                "",
                "| ID | BM25 R@5 / MRR | Vetorial R@5 / MRR | Híbrido R@5 / MRR | Híbrido vs BM25 | Híbrido vs vetorial |",
                "|---|---|---|---|---|---|",
            ]
        )
        for question_id in answerable_ids:
            lexical = bm25_by_id[question_id]
            dense = vector_by_id[question_id]
            fused = hybrid_by_id[question_id]
            versus_bm25 = _status(fused, lexical)
            versus_vector = _status(fused, dense)
            if versus_bm25 == versus_vector == "melhor":
                improved_both.append(question_id)
            if versus_bm25 == versus_vector == "pior":
                worse_both.append(question_id)
            if versus_bm25 == "melhor":
                improved_vs_bm25.append(question_id)
            elif versus_bm25 == "pior":
                worse_vs_bm25.append(question_id)
            elif versus_bm25 == "misto":
                mixed_vs_bm25.append(question_id)
            if versus_vector == "melhor":
                improved_vs_vector.append(question_id)
            elif versus_vector == "pior":
                worse_vs_vector.append(question_id)
            elif versus_vector == "misto":
                mixed_vs_vector.append(question_id)
            if (
                (lexical.metrics.recall_at_5 or 0.0) == 0
                or (dense.metrics.recall_at_5 or 0.0) == 0
            ):
                if (fused.metrics.recall_at_5 or 0.0) > 0:
                    resolved_previous.append(question_id)
                else:
                    unresolved_previous.append(question_id)
            lines.append(
                f"| `{question_id}` | {_metric_value(lexical.metrics.recall_at_5)} / "
                f"{_metric_value(lexical.metrics.reciprocal_rank)} | "
                f"{_metric_value(dense.metrics.recall_at_5)} / {_metric_value(dense.metrics.reciprocal_rank)} | "
                f"{_metric_value(fused.metrics.recall_at_5)} / {_metric_value(fused.metrics.reciprocal_rank)} | "
                f"{versus_bm25} | {versus_vector} |"
            )
        lines.extend(
            [
                "",
                "Melhorou frente a ambos: "
                + (", ".join("`" + item + "`" for item in improved_both) or "nenhuma")
                + ".",
                "Piorou frente a ambos: "
                + (", ".join("`" + item + "`" for item in worse_both) or "nenhuma")
                + ".",
                "Melhorou/piorou frente a BM25: "
                + (", ".join("`" + item + "`" for item in improved_vs_bm25) or "nenhuma melhora")
                + " / "
                + (", ".join("`" + item + "`" for item in worse_vs_bm25) or "nenhuma piora")
                + (" (trade-offs: " + ", ".join("`" + item + "`" for item in mixed_vs_bm25) + ")" if mixed_vs_bm25 else "")
                + ".",
                "Melhorou/piorou frente à busca vetorial: "
                + (", ".join("`" + item + "`" for item in improved_vs_vector) or "nenhuma melhora")
                + " / "
                + (", ".join("`" + item + "`" for item in worse_vs_vector) or "nenhuma piora")
                + (" (trade-offs: " + ", ".join("`" + item + "`" for item in mixed_vs_vector) + ")" if mixed_vs_vector else "")
                + ".",
                "",
                "### Problemas de recuperação observados nas linhas de base",
                "",
                "Consideram-se problemas anteriores as perguntas em que BM25 ou vetorial não encontrou nenhum "
                "chunk esperado no top 5. A resolução aqui significa apenas que o híbrido encontrou pelo menos "
                "um chunk esperado no top 5; isso não implica resposta gerada correta.",
                "- Resolvidos pelo híbrido: "
                + (", ".join("`" + item + "`" for item in resolved_previous) or "nenhum")
                + ".",
                "- Ainda sem chunk esperado no top 5: "
                + (", ".join("`" + item + "`" for item in unresolved_previous) or "nenhum")
                + ".",
                "",
                "## Resultados por seção",
                "",
                "Recall@5 médio por seção respondível; em empates, todos os mecanismos são mostrados.",
                "",
                "| Seção | N | BM25 R@5 | Vetorial R@5 | Híbrido R@5 | Melhor na seção |",
                "|---|---:|---:|---:|---:|---|",
                *_section_rows(bm25, vector, hybrid),
                "",
                "## Perguntas sem resposta documental",
                "",
                f"BM25: {bm25.unanswerable_question_count}; vetorial: {vector.unanswerable_question_count}; "
                f"híbrido: {hybrid.unanswerable_question_count}. Não há chunks-ouro e esses itens não entram "
                "nas métricas de recuperação. A busca híbrida não implementa abstenção; consulte os resultados "
                "por pergunta no relatório individual para ver os chunks que ainda são retornados.",
                "",
            ]
        )

    lines.extend(
        [
            "## Interpretação e limites",
            "",
            "BM25 usa correspondência lexical; a busca vetorial usa embeddings locais e distância cosseno; "
            "o híbrido combina somente as posições dos dois rankings com RRF e não soma scores em escalas "
            "diferentes. Os resultados medem recuperação de chunks, não qualidade de respostas geradas.",
            "A avaliação contém 40 perguntas e serve para comparação exploratória. Evite escolher parâmetros "
            "RRF apenas pela melhor pontuação neste dataset; valide-os também em perguntas novas.",
            "",
        ]
    )
    return "\n".join(lines)


def write_comparison(
    bm25: EvaluationReport,
    vector: EvaluationReport | None,
    hybrid: EvaluationReport | None = None,
    *,
    vector_status: str | None = None,
    hybrid_status: str | None = None,
    path: str | Path,
) -> Path:
    output = Path(path).expanduser()
    if not output.is_absolute():
        output = PROJECT_ROOT / output
    output = output.resolve()
    try:
        output.relative_to(PROJECT_ROOT.resolve())
    except ValueError as exc:
        raise ValueError("A comparação precisa ser salva dentro do workspace do projeto") from exc
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(
        render_comparison(
            bm25,
            vector,
            hybrid,
            vector_status=vector_status,
            hybrid_status=hybrid_status,
        ),
        encoding="utf-8",
    )
    return output
