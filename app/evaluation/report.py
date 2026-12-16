from __future__ import annotations

from collections import Counter
from pathlib import Path

from app.core.config import PROJECT_ROOT
from app.evaluation.schemas import EvaluationReport, QADataset


def _format_metric(value: float | None) -> str:
    return "N/A" if value is None else f"{value:.3f} ({value:.1%})"


def _metric_table(summary) -> list[str]:
    return [
        f"| {summary.question_count} | {_format_metric(summary.recall_at_1)} | "
        f"{_format_metric(summary.recall_at_3)} | {_format_metric(summary.recall_at_5)} | "
        f"{_format_metric(summary.precision_at_1)} | {_format_metric(summary.precision_at_3)} | "
        f"{_format_metric(summary.precision_at_5)} | {_format_metric(summary.mrr)} | "
        f"{summary.at_least_one_expected_found_at_5} | {summary.all_expected_found_at_5} |"
    ]


def render_report(report: EvaluationReport, dataset: QADataset) -> str:
    is_bm25 = report.strategy.startswith("BM25 lexical")
    is_vector = report.strategy.startswith("Busca vetorial")
    is_hybrid = report.strategy.startswith("Reciprocal Rank Fusion")
    if is_bm25:
        unanswerable_note = (
            "A busca lexical ainda pode retornar chunks com termos coincidentes; isso não demonstra "
            "que a resposta esteja no documento nem que o sistema reconheça quando deve se abster."
        )
        strategy_limitations = [
            "A busca BM25 depende de sobreposição de palavras após normalização de caixa e acentos; "
            "não identifica paráfrases ou equivalência semântica sem termos em comum.",
            "Não há stemming nem expansão de sinônimos; variações morfológicas podem reduzir a pontuação.",
        ]
    elif is_vector:
        unanswerable_note = (
            "A busca vetorial ainda pode retornar chunks próximos no espaço dos embeddings; isso não "
            "demonstra que a resposta esteja no documento nem que o sistema reconheça quando deve se abster."
        )
        strategy_limitations = [
            "A relevância depende do modelo de embeddings, da representação da consulta e da distância cosseno; "
            "proximidade vetorial não garante que o chunk contenha a resposta completa.",
            "Não há limiar de similaridade para rejeitar perguntas sem suporte; a recuperação não decide sozinha "
            "quando o sistema deve se abster.",
        ]
    elif is_hybrid:
        unanswerable_note = (
            "A fusão ainda pode retornar chunks bem posicionados nos rankings de origem; isso não demonstra "
            "que a resposta esteja no documento nem que o sistema reconheça quando deve se abster."
        )
        strategy_limitations = [
            "O RRF depende dos candidatos recuperados por cada mecanismo; chunks que não aparecem nos rankings "
            "de origem não podem ser promovidos pela fusão.",
            "O valor de k e os tamanhos dos rankings de entrada afetam o resultado. As 40 perguntas atuais "
            "são uma amostra exploratória e não devem ser usadas sozinhas para escolher parâmetros finais.",
            "O RRF combina posições, não as pontuações originais BM25 e vetoriais, que têm escalas diferentes.",
        ]
    else:
        unanswerable_note = (
            "O mecanismo pode retornar chunks para uma pergunta sem suporte documental; isso não demonstra "
            "que a resposta esteja no documento nem que o sistema reconheça quando deve se abster."
        )
        strategy_limitations = [
            "A relevância dos resultados depende do mecanismo de recuperação e não garante que um chunk "
            "contenha a resposta completa.",
        ]

    lines = [
        "# Avaliação da recuperação de chunks",
        "",
        f"- Executado em: `{report.generated_at}` (horário local, ISO-8601)",
        f"- Fonte: `{report.dataset_source}`",
        f"- Perguntas avaliadas: **{report.total_questions}**",
        f"- Chunks no corpus: **{report.chunk_count}**",
        f"- Top K por pergunta: **{report.top_k}**",
        "",
        "## Estratégia",
        "",
        report.strategy,
        "",
        "A avaliação usa o mecanismo indicado acima e compara os resultados ao mesmo dataset e às mesmas "
        "métricas. A execução mede recuperação de chunks e não gera respostas.",
        "",
        "## Métricas",
        "",
        "Métricas de ranking são calculadas somente para perguntas respondíveis, pois perguntas "
        "sem chunks-ouro não têm recuperação correta definida. Recall@K divide os chunks-ouro "
        "encontrados em K pelo total de chunks-ouro da pergunta. Precision@K divide os relevantes "
        "recuperados por K. MRR é a média do inverso da posição do primeiro chunk relevante. "
        "Contagens de sucesso usam o top 5.",
        "",
        "| N | Recall@1 | Recall@3 | Recall@5 | Precision@1 | Precision@3 | Precision@5 | MRR | ≥1 ouro no top 5 | Todos os chunks-ouro no top 5 |",
        "|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
        *_metric_table(report.metrics),
        "",
        "### Perguntas respondíveis com múltiplos chunks",
        "",
        "| N | Recall@1 | Recall@3 | Recall@5 | Precision@1 | Precision@3 | Precision@5 | MRR | ≥1 ouro no top 5 | Todos os chunks-ouro no top 5 |",
        "|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
        *_metric_table(report.multiple_chunk_metrics),
        "",
        "## Perguntas sem resposta documental",
        "",
        f"Foram avaliadas **{report.unanswerable_question_count}** perguntas marcadas como não respondíveis no dataset. "
        "Elas não entram nas métricas de recuperação nem contam como erro: não há chunks-ouro para comparar. "
        + unanswerable_note,
        "",
        "| ID | Detalhe não coberto | Chunks retornados (sem julgamento de acerto) |",
        "|---|---|---|",
    ]
    by_id = {question.id: question for question in dataset.questions}
    for result in report.question_results:
        if result.answerable:
            continue
        question = by_id[result.id]
        retrieved = ", ".join(str(hit.chunk_index) for hit in result.retrieved) or "nenhum"
        detail = question.unanswerable_detail or "não especificado"
        lines.append(f"| `{result.id}` | {detail} | {retrieved} |")

    lines.extend(
        [
            "",
            "## Resultados por pergunta",
            "",
            "Posições são 1-based; `—` indica que nenhum chunk-ouro apareceu no top K. Para perguntas "
            "sem resposta, chunks-ouro, posições e julgamento de completude são N/A.",
            "",
            "| ID | Pergunta | Respondível | Chunks esperados | Chunks recuperados (posição, score) | Posição dos esperados | Todos encontrados? |",
            "|---|---|:---:|---|---|---|:---:|",
        ]
    )
    for result in report.question_results:
        expected = ", ".join(map(str, result.expected_chunks)) or "N/A"
        retrieved = ", ".join(
            f"{hit.chunk_index} (#{position}, {hit.score:.3f})"
            for position, hit in enumerate(result.retrieved, start=1)
        ) or "nenhum"
        if result.answerable:
            positions = ", ".join(
                f"{chunk_id}: #{position}" if position is not None else f"{chunk_id}: —"
                for chunk_id, position in result.expected_positions.items()
            )
            all_found = "sim" if result.all_expected_found else "não"
        else:
            positions = "N/A — pergunta sem resposta documental"
            all_found = "N/A"
        question_text = result.question.replace("|", "\\|").replace("\n", " ")
        lines.append(
            f"| `{result.id}` | {question_text} | {'sim' if result.answerable else 'não'} | "
            f"{expected} | {retrieved} | {positions} | {all_found} |"
        )

    answerable_results = [result for result in report.question_results if result.answerable]
    worst = sorted(
        answerable_results,
        key=lambda result: (
            result.metrics.recall_at_5 or 0.0,
            result.metrics.reciprocal_rank or 0.0,
            result.id,
        ),
    )[:5]
    lines.extend(["", "## Casos com pior desempenho", ""])
    if worst:
        for result in worst:
            retrieved_ids = [hit.chunk_index for hit in result.retrieved]
            lines.append(
                f"- `{result.id}` — Recall@5 {_format_metric(result.metrics.recall_at_5)}, "
                f"MRR {_format_metric(result.metrics.reciprocal_rank)}; esperados "
                f"{result.expected_chunks}, recuperados {retrieved_ids}."
            )
    else:
        lines.append("Não há perguntas respondíveis para ranquear.")

    section_counts = Counter(
        section
        for question in dataset.questions
        for section in (question.expected_section or "Sem seção").split("; ")
    )
    lines.extend(["", "## Cobertura do dataset", "", "| Seção esperada | Perguntas |", "|---|---:|"])
    for section, count in sorted(section_counts.items()):
        lines.append(f"| {section} | {count} |")

    lines.extend(
        [
            "",
            "## Limitações e possíveis melhorias",
            "",
            *[f"- {limitation}" for limitation in strategy_limitations],
            "- Os títulos de seção aparecem no conteúdo dos chunks e podem influenciar a pontuação quando "
            "a pergunta repete esses termos.",
            "- A inspeção dos chunks desta ingestão encontrou cinco começos com fragmentos da sobreposição "
            "(índices 11, 16, 21, 22 e 23). Ajustar a sobreposição para preferir limites de sentença pode "
            "reduzir esse ruído sem alterar o documento-fonte.",
            "- A busca não decide se uma pergunta pode ser respondida; os casos sem resposta foram rotulados "
            "pelo dataset e precisam de avaliação própria de abstenção quando houver um sistema de resposta.",
            "- Outros mecanismos podem implementar a interface `Retriever` e ser comparados com o mesmo "
            "dataset e as mesmas métricas.",
            "",
        ]
    )
    return "\n".join(lines)


def write_report(report: EvaluationReport, dataset: QADataset, path: str | Path) -> Path:
    selected_path = Path(path).expanduser()
    if not selected_path.is_absolute():
        selected_path = Path.cwd() / selected_path
    selected_path = selected_path.resolve()
    try:
        selected_path.relative_to(PROJECT_ROOT.resolve())
    except ValueError as exc:
        raise ValueError("O relatório precisa ser salvo dentro do workspace do projeto") from exc
    selected_path.parent.mkdir(parents=True, exist_ok=True)
    selected_path.write_text(render_report(report, dataset), encoding="utf-8")
    return selected_path
