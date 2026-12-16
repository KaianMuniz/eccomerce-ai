from __future__ import annotations

from pathlib import Path

from app.core.config import PROJECT_ROOT
from app.evaluation.schemas import EvaluationReport


def _metric_value(value: float | None) -> str:
    return "N/A" if value is None else f"{value:.3f}"


def _metric_row(name: str, report: EvaluationReport | None) -> str:
    if report is None:
        return f"| {name} | N/A | N/A | N/A | N/A | N/A | N/A | N/A | N/A |"
    metrics = report.metrics
    return (
        f"| {name} | {report.answerable_question_count} | {_metric_value(metrics.recall_at_1)} | "
        f"{_metric_value(metrics.recall_at_3)} | {_metric_value(metrics.recall_at_5)} | "
        f"{_metric_value(metrics.precision_at_1)} | {_metric_value(metrics.precision_at_3)} | "
        f"{_metric_value(metrics.precision_at_5)} | {_metric_value(metrics.mrr)} |"
    )


def render_comparison(
    bm25: EvaluationReport,
    vector: EvaluationReport | None,
    *,
    vector_status: str | None = None,
) -> str:
    lines = [
        "# Comparação de mecanismos de recuperação",
        "",
        f"- Dataset: `{bm25.dataset_source}` ({bm25.total_questions} perguntas)",
        f"- Chunks: {bm25.chunk_count}",
        f"- BM25 executado em: `{bm25.generated_at}`",
        f"- Vetorial executado em: `{vector.generated_at}`" if vector else "- Vetorial: não avaliada nesta execução",
        "",
        "Métricas calculadas somente nas perguntas respondíveis. Perguntas sem resposta documental ficam "
        "fora dos cálculos e não são consideradas falhas de recuperação. As duas linhas usam os mesmos "
        "chunks e o mesmo conjunto de perguntas; o valor de K é 5.",
        "",
        "| Retriever | Respondíveis | Recall@1 | Recall@3 | Recall@5 | Precision@1 | Precision@3 | Precision@5 | MRR |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|",
        _metric_row("BM25 lexical", bm25),
        _metric_row("ChromaDB + Ollama", vector),
        "",
    ]
    if vector is None:
        lines.extend(
            [
                f"**Resultado vetorial:** sem métrica registrada. {vector_status or 'O retriever vetorial ainda não foi executado.'}",
                "",
                "Após instalar/iniciar Ollama, obter o modelo configurado e indexar os chunks, execute "
                "`python -m app.evaluation.run --retriever vector` para gerar o relatório vetorial e atualizar esta comparação.",
                "",
            ]
        )
    else:
        if bm25.total_questions != vector.total_questions or bm25.dataset_source != vector.dataset_source:
            raise ValueError("As execuções comparadas precisam usar o mesmo dataset")
        lines.extend(
            [
                "## Perguntas com múltiplos chunks esperados",
                "",
                "| Retriever | N | Recall@1 | Recall@3 | Recall@5 | MRR | Todos os chunks no top 5 |",
                "|---|---:|---:|---:|---:|---:|---:|",
                f"| BM25 lexical | {bm25.multiple_chunk_metrics.question_count} | "
                f"{_metric_value(bm25.multiple_chunk_metrics.recall_at_1)} | "
                f"{_metric_value(bm25.multiple_chunk_metrics.recall_at_3)} | "
                f"{_metric_value(bm25.multiple_chunk_metrics.recall_at_5)} | "
                f"{_metric_value(bm25.multiple_chunk_metrics.mrr)} | "
                f"{bm25.multiple_chunk_metrics.all_expected_found_at_5} |",
                f"| ChromaDB + Ollama | {vector.multiple_chunk_metrics.question_count} | "
                f"{_metric_value(vector.multiple_chunk_metrics.recall_at_1)} | "
                f"{_metric_value(vector.multiple_chunk_metrics.recall_at_3)} | "
                f"{_metric_value(vector.multiple_chunk_metrics.recall_at_5)} | "
                f"{_metric_value(vector.multiple_chunk_metrics.mrr)} | "
                f"{vector.multiple_chunk_metrics.all_expected_found_at_5} |",
                "",
                "## Perguntas sem resposta documental",
                "",
                f"BM25: {bm25.unanswerable_question_count}; vetorial: {vector.unanswerable_question_count}. "
                "Estes itens são mostrados nos relatórios individuais, sem métrica de relevância porque não têm chunks-ouro.",
                "",
            ]
        )
    lines.extend(
        [
            "## Limitações da comparação",
            "",
            "BM25 é busca lexical, enquanto o retriever vetorial compara embeddings gerados localmente pelo modelo configurado e distância cosseno. "
            "A comparação mede a recuperação de chunks esperados; não mede qualidade de respostas geradas. "
            "Os resultados dependem da versão do modelo, dos chunks e dos parâmetros documentados nos relatórios individuais.",
            "",
        ]
    )
    return "\n".join(lines)


def write_comparison(
    bm25: EvaluationReport,
    vector: EvaluationReport | None,
    *,
    vector_status: str | None = None,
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
        render_comparison(bm25, vector, vector_status=vector_status),
        encoding="utf-8",
    )
    return output
