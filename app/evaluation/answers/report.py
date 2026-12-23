from __future__ import annotations

from pathlib import Path

from app.core.config import PROJECT_ROOT
from app.evaluation.answers.schemas import AnswerEvaluationReport
from app.evaluation.answers.runner import write_checkpoint


def _score(value: float | None) -> str:
    return "N/A" if value is None else f"{value:.2f}/5"


def _rate(value: float | None) -> str:
    return "N/A" if value is None else f"{value:.3f}"


def _duration(value: float | None) -> str:
    return "N/A" if value is None else f"{value:.2f} s"


def _source_list(sources) -> str:
    if not sources:
        return "nenhuma"
    return "; ".join(
        f"{source.source_id} → `{source.source}` chunk {source.chunk_index}"
        f"{f' — {source.section}' if source.section else ''}"
        for source in sources
    )


def render_summary(report: AnswerEvaluationReport) -> str:
    metrics = report.metrics
    config = report.config
    judge_same_model = config.generation_model == config.judge_model
    lines = [
        "# Avaliação de respostas RAG — resumo",
        "",
        f"- Execução: `{report.generated_at}`",
        f"- Dataset: `{report.dataset_source}` ({metrics.total_questions} perguntas)",
        f"- Gerações concluídas: {metrics.completed_generations}; erros de geração: {metrics.generation_errors}",
        f"- Avaliações do juiz concluídas: {metrics.completed_judgements}; erros do juiz: {metrics.judge_errors}",
        f"- URL Ollama: `{config.ollama_base_url}`",
        f"- Recuperação: {config.retrieval_strategy}",
        f"- Embeddings: `{config.embedding_model}`",
        f"- Geração: `{config.generation_model}`, temperatura {config.generation_temperature}, "
        f"máximo {config.generation_max_tokens} tokens, timeout {config.generation_timeout_seconds}s",
        f"- Contexto: top {config.retrieval_top_k}; até {config.max_context_chunks} chunks / "
        f"{config.max_context_chars} caracteres",
        f"- RRF: k={config.hybrid_rrf_k}; candidatos BM25={config.hybrid_bm25_candidate_k}; "
        f"vetorial={config.hybrid_vector_candidate_k}",
        f"- Juiz: `{config.judge_model}`, temperatura {config.judge_temperature}, "
        f"máximo {config.judge_max_tokens} tokens, timeout {config.judge_timeout_seconds}s; "
        f"rubrica {config.judge_rubric_version}",
        "",
        "## Métricas gerais",
        "",
        "| Métrica | Valor |",
        "|---|---:|",
        f"| Perguntas respondíveis | {metrics.answerable_questions} |",
        f"| Perguntas sem resposta documental | {metrics.unanswerable_questions} |",
        f"| Resposta documental completa | {metrics.grounded_answer_count} |",
        f"| Resposta parcial com detalhe ausente | {metrics.partial_answer_count} |",
        f"| Abstenção explícita sem resposta parcial útil | {metrics.explicit_abstention_count} |",
        f"| Tempo médio de geração | {_duration(metrics.mean_generation_seconds)} |",
        f"| Tempo médio do juiz | {_duration(metrics.mean_judge_seconds)} |",
        f"| Correção média (juiz, 1–5) | {_score(metrics.mean_correctness_score)} |",
        f"| Fidelidade média (juiz, 1–5) | {_score(metrics.mean_faithfulness_score)} |",
        f"| Completude média (juiz, 1–5) | {_score(metrics.mean_completeness_score)} |",
        f"| Suporte das citações (juiz, 1–5) | {_score(metrics.mean_citation_support_score)} |",
        f"| Afirmações não sustentadas listadas pelo juiz | {metrics.unsupported_claim_count} |",
        f"| Itens de resposta esperada omitidos | {metrics.omitted_expected_information_count} |",
        f"| Sinalizações de conhecimento externo | {metrics.external_knowledge_flag_count} |",
        f"| Erros de validação de citações | {metrics.citation_validation_failures} |",
        "",
        "As notas do juiz são avaliações heurísticas, não verdade absoluta. O juiz usa o mesmo contexto enviado "
        "ao gerador e não pode usar conhecimento externo. "
        + (
            "Geração e juiz usam o mesmo nome de modelo; isso pode introduzir viés de autoavaliação e concordância."
            if judge_same_model
            else "Geração e juiz usam modelos configurados separadamente."
        ),
        "",
        "## Relatórios detalhados",
        "",
        "- [Abstenção](answer_evaluation_abstention.md)",
        "- [Correção e fidelidade](answer_evaluation_quality.md)",
        "- [Citações](answer_evaluation_citations.md)",
        "- [Perguntas individuais](answer_evaluation_questions.md)",
        "",
    ]
    return "\n".join(lines)


def render_abstention(report: AnswerEvaluationReport) -> str:
    metrics = report.metrics
    generated = [item for item in report.questions if item.abstained is not None]
    tp = [item for item in generated if not item.answerable and item.abstained]
    fp = [item for item in generated if item.answerable and item.abstained]
    fn = [item for item in generated if not item.answerable and not item.abstained]
    tn = [item for item in generated if item.answerable and not item.abstained]
    lines = [
        "# Avaliação de respostas RAG — abstenção",
        "",
        f"- Execução: `{report.generated_at}`",
        "- Classe positiva real: pergunta sem resposta suficiente no documento.",
        "- Previsão positiva: o pipeline marcou `abstained=true`.",
        "- Erros de geração são excluídos da matriz de confusão e apresentados separadamente.",
        "",
        "| Métrica | Valor |",
        "|---|---:|",
        f"| Precisão de abstenção | {_rate(metrics.abstention_precision)} |",
        f"| Recall de abstenção | {_rate(metrics.abstention_recall)} |",
        f"| F1 de abstenção | {_rate(metrics.abstention_f1)} |",
        f"| Acurácia de classificação | {_rate(metrics.abstention_accuracy)} |",
        f"| Cobertura respondível (respondidas entre respondíveis) | {_rate(metrics.answer_coverage_on_answerable)} |",
        "",
        "## Matriz de confusão",
        "",
        "| | Modelo absteve | Modelo respondeu |",
        "|---|---:|---:|",
        f"| Sem resposta documental (positiva) | TP {len(tp)} | FN {len(fn)} |",
        f"| Respondível (negativa) | FP {len(fp)} | TN {len(tn)} |",
        "",
    ]
    for title, items in (
        ("Absteve corretamente (TP)", tp),
        ("Respondeu sem suporte documental (FN)", fn),
        ("Absteve apesar de haver resposta (FP)", fp),
    ):
        lines.extend([f"## {title}", ""])
        if items:
            lines.extend(f"- `{item.question_id}` — {item.question}" for item in items)
        else:
            lines.append("Nenhuma ocorrência.")
        lines.append("")
    return "\n".join(lines)


def render_quality(report: AnswerEvaluationReport) -> str:
    metrics = report.metrics
    judged = [item for item in report.questions if item.judge_assessment is not None]
    lines = [
        "# Avaliação de respostas RAG — correção e fidelidade",
        "",
        f"- Execução: `{report.generated_at}`",
        "- Todas as notas são de 1 a 5, geradas por um LLM juiz e acompanhadas por justificativas. "
        "Não constituem uma verificação independente nem verdade absoluta.",
        "",
        "| Dimensão | Média | Ocorrências registradas |",
        "|---|---:|---:|",
        f"| Correção | {_score(metrics.mean_correctness_score)} | {sum(item.judge_assessment.correctness_score <= 2 for item in judged)} notas ≤ 2 |",
        f"| Fidelidade ao contexto | {_score(metrics.mean_faithfulness_score)} | {metrics.unsupported_claim_count} afirmações não sustentadas |",
        f"| Completude | {_score(metrics.mean_completeness_score)} | {metrics.omitted_expected_information_count} omissões listadas |",
        f"| Uso de conhecimento externo sinalizado | — | {metrics.external_knowledge_flag_count} respostas |",
        "",
        "## Discriminação das notas do juiz",
        "",
    ]
    totals = {
        item.question_id: (
            item.judge_assessment.correctness_score
            + item.judge_assessment.faithfulness_score
            + item.judge_assessment.completeness_score
            + item.judge_assessment.citation_support_score
        )
        for item in judged
    }
    if not judged:
        lines.append("O juiz não concluiu avaliações nesta execução.")
    elif all(total == 20 for total in totals.values()):
        lines.append(
            f"Todas as {len(judged)} avaliações concluídas empataram na pontuação máxima de 20/20. "
            "O juiz não diferenciou respostas; isso não é prova independente de qualidade e pode indicar "
            "baixa discriminação ou viés de autoavaliação, pois foi usado o mesmo modelo na geração e no julgamento."
        )
    else:
        ranked = sorted(judged, key=lambda item: (totals[item.question_id], item.question_id))
        lines.append("Amostra das dez respostas com menor soma de notas (máximo 20):")
    for item in ranked[:10] if judged and not all(total == 20 for total in totals.values()) else []:
        assessment = item.judge_assessment
        lines.extend(
            [
                f"### `{item.question_id}` — {item.question}",
                "",
                f"- Correção: {assessment.correctness_score}/5 — {assessment.correctness_justification}",
                f"- Fidelidade: {assessment.faithfulness_score}/5 — {assessment.faithfulness_justification}",
                f"- Completude: {assessment.completeness_score}/5 — {assessment.completeness_justification}",
                f"- Conhecimento externo sinalizado: {'sim' if assessment.uses_external_knowledge else 'não'}",
                f"- Afirmações não sustentadas: {'; '.join(assessment.unsupported_claims) or 'nenhuma listada'}",
                f"- Informações esperadas omitidas: {'; '.join(assessment.omitted_expected_information) or 'nenhuma listada'}",
                f"- Resposta gerada: {item.generated_answer or 'indisponível'}",
                "",
            ]
        )

    generation_errors = [item for item in report.questions if item.generation_error]
    judge_errors = [item for item in report.questions if item.judge_error]
    lines.extend(["## Erros técnicos", ""])
    if not generation_errors and not judge_errors:
        lines.append("Nenhum erro técnico registrado.")
    for item in generation_errors:
        lines.append(f"- `{item.question_id}` geração: `{item.generation_error}`")
    for item in judge_errors:
        lines.append(f"- `{item.question_id}` juiz: `{item.judge_error}`")
    lines.extend(
        [
            "",
            "## Hipóteses de melhoria a partir dos casos avaliados",
            "",
        ]
    )
    omissions = [item for item in judged if item.judge_assessment.omitted_expected_information]
    unsupported = [item for item in judged if item.judge_assessment.unsupported_claims]
    if omissions:
        lines.append(
            f"- Há omissões listadas em {len(omissions)} respostas. Revise o tamanho/ordem do contexto e ajuste "
            "o prompt para responder a cada condição da pergunta em itens separados. Esta é uma hipótese, não uma causa comprovada."
        )
    if unsupported:
        lines.append(
            f"- Há afirmações não sustentadas listadas em {len(unsupported)} respostas. Compare os chunks enviados "
            "com os citados e teste uma instrução de abstenção mais estrita. Esta é uma hipótese, não uma causa comprovada."
        )
    if not omissions and not unsupported:
        lines.append("O juiz não listou omissões ou afirmações não sustentadas nesta execução.")
    lines.append("")
    return "\n".join(lines)


def render_citations(report: AnswerEvaluationReport) -> str:
    metrics = report.metrics
    generated = [item for item in report.questions if item.generated_answer is not None]
    problematic = [
        item
        for item in generated
        if item.citation_integrity_passed is False
        or (item.judge_assessment and item.judge_assessment.citation_support_score <= 2)
        or (item.judge_assessment and item.judge_assessment.unnecessary_citations)
    ]
    lines = [
        "# Avaliação de respostas RAG — citações",
        "",
        f"- Execução: `{report.generated_at}`",
        "- Integridade técnica verifica se cada referência citada pertence aos chunks enviados ao gerador.",
        "- Suporte semântico é avaliado separadamente pelo juiz. Uma referência existente não prova que o chunk sustenta a resposta.",
        "",
        "| Métrica | Valor |",
        "|---|---:|",
        f"| Referências citadas | {metrics.cited_reference_count} |",
        f"| Referências presentes no contexto enviado | {metrics.valid_cited_reference_count} |",
        f"| Integridade das referências não vazias | {_rate(metrics.cited_reference_integrity_rate)} |",
        f"| Respostas dadas sem citações | {metrics.answered_without_citations} |",
        f"| Falhas de validação no pipeline | {metrics.citation_validation_failures} |",
        f"| Suporte semântico médio (juiz, 1–5) | {_score(metrics.mean_citation_support_score)} |",
        f"| Citações consideradas desnecessárias pelo juiz | {metrics.unnecessary_citation_count} |",
        "",
        "## Casos para revisão",
        "",
    ]
    if not problematic:
        lines.append("Nenhuma referência inválida ou pontuação baixa/desnecessária foi registrada pelo pipeline/juiz.")
    for item in problematic:
        lines.extend(
            [
                f"### `{item.question_id}` — {item.question}",
                "",
                f"- Enviadas: {_source_list(item.retrieved_sources)}",
                f"- Citadas: {_source_list(item.cited_sources)}",
                f"- Integridade técnica: {item.citation_integrity_passed}; motivo: {item.citation_validation_issue or 'nenhum'}",
                f"- Suporte semântico: {_score(item.judge_assessment.citation_support_score) if item.judge_assessment else 'juiz indisponível'}",
                f"- Justificativa: {item.judge_assessment.citation_support_justification if item.judge_assessment else 'N/A'}",
                f"- Citações desnecessárias: {'; '.join(item.judge_assessment.unnecessary_citations) if item.judge_assessment else 'N/A'}",
                "",
            ]
        )
    return "\n".join(lines)


def render_questions(report: AnswerEvaluationReport) -> str:
    lines = [
        "# Avaliação de respostas RAG — perguntas individuais",
        "",
        f"- Execução: `{report.generated_at}`",
        f"- Total registrado: {len(report.questions)} perguntas.",
        "",
    ]
    for item in report.questions:
        lines.extend(
            [
                f"## `{item.question_id}` — {item.question}",
                "",
                f"- Respondível no dataset: {'sim' if item.answerable else 'não'}",
                f"- Absteve: {'sim' if item.abstained else 'não' if item.abstained is not None else 'sem resposta por erro'}",
                f"- Status da cobertura: {item.response_status or 'não registrado na execução histórica'}",
                f"- Resposta esperada/critério: {item.expected_answer}",
                f"- Seção/chunks esperados: {item.expected_section or 'N/A'} / {item.expected_chunks or 'nenhum'}",
                f"- Trechos de apoio: {'; '.join(item.supporting_excerpt) or 'nenhum (pergunta sem resposta documental)'}",
                f"- Resposta gerada: {item.generated_answer or 'indisponível'}",
                f"- Fontes recuperadas e enviadas: {_source_list(item.retrieved_sources)}",
                f"- Chunks citados: {item.cited_chunks or 'nenhum'}; referências: {_source_list(item.cited_sources)}",
                f"- Integridade das citações: {item.citation_integrity_passed}; motivo: {item.citation_validation_issue or 'nenhum'}",
                f"- Tempo geração/juiz: {_duration(item.generation_seconds)} / {_duration(item.judge_seconds)}",
            ]
        )
        if item.judge_assessment:
            judge = item.judge_assessment
            lines.extend(
                [
                    f"- Correção: {judge.correctness_score}/5 — {judge.correctness_justification}",
                    f"- Fidelidade: {judge.faithfulness_score}/5 — {judge.faithfulness_justification}",
                    f"- Completude: {judge.completeness_score}/5 — {judge.completeness_justification}",
                    f"- Suporte das citações: {judge.citation_support_score}/5 — {judge.citation_support_justification}",
                    f"- Conhecimento externo sinalizado: {'sim' if judge.uses_external_knowledge else 'não'}",
                    f"- Afirmações não sustentadas: {'; '.join(judge.unsupported_claims) or 'nenhuma listada'}",
                    f"- Omissões: {'; '.join(judge.omitted_expected_information) or 'nenhuma listada'}",
                    f"- Citações desnecessárias: {'; '.join(judge.unnecessary_citations) or 'nenhuma listada'}",
                ]
            )
        if item.generation_error:
            lines.append(f"- Erro de geração: `{item.generation_error}`")
        if item.judge_error:
            lines.append(f"- Erro do juiz: `{item.judge_error}`")
        lines.append("")
    return "\n".join(lines)


def _citation_chunks(item) -> str:
    if not item.cited_sources:
        return "nenhum"
    return ", ".join(
        f"{source.source_id}: chunk {source.chunk_index}"
        for source in item.cited_sources
    )


def render_stage_9_1_comparison(
    baseline: AnswerEvaluationReport,
    updated: AnswerEvaluationReport,
) -> str:
    baseline_by_id = {item.question_id: item for item in baseline.questions}
    updated_by_id = {item.question_id: item for item in updated.questions}
    if not updated_by_id or set(updated_by_id) - set(baseline_by_id):
        raise ValueError("A comparação precisa usar perguntas já presentes na avaliação original")

    metrics = updated.metrics
    lines = [
        "# Etapa 9.1 — Comparação direcionada de abstenção e citações",
        "",
        f"- Avaliação atual: `{updated.generated_at}` ({metrics.total_questions} perguntas)",
        f"- Baseline preservada: `{baseline.generated_at}` (checkpoint integral da Etapa 9)",
        f"- Modelo de geração: `{updated.config.generation_model}`; temperatura {updated.config.generation_temperature}",
        f"- Modelo juiz: `{updated.config.judge_model}`; temperatura {updated.config.judge_temperature}",
        "- Escopo: quatro perguntas sem resposta documental e `refund-03`; nenhuma outra pergunta foi executada.",
        "",
        "## Resumo novo",
        "",
        f"- Respondidas com cobertura completa: {metrics.grounded_answer_count}.",
        f"- Respostas parciais que reconhecem detalhe ausente: {metrics.partial_answer_count}.",
        f"- Abstenções explícitas sem resposta parcial útil: {metrics.explicit_abstention_count}.",
        f"- Abstenção — precisão { _rate(metrics.abstention_precision) }, recall { _rate(metrics.abstention_recall) }, "
        f"F1 { _rate(metrics.abstention_f1) }.",
        f"- Notas do juiz: correção {_score(metrics.mean_correctness_score)}, fidelidade "
        f"{_score(metrics.mean_faithfulness_score)}, completude {_score(metrics.mean_completeness_score)}, "
        f"suporte de citações {_score(metrics.mean_citation_support_score)}.",
        "",
        "## Antes e depois",
        "",
        "| ID | Abstenção anterior | Status novo / abstained | Chunks citados antes | Chunks citados agora |",
        "|---|---|---|---|---|",
    ]
    for question_id in updated_by_id:
        old = baseline_by_id[question_id]
        current = updated_by_id[question_id]
        old_abstention = "sim" if old.abstained else "não" if old.abstained is not None else "indisponível"
        new_status = current.response_status or "indisponível"
        new_abstention = "sim" if current.abstained else "não" if current.abstained is not None else "indisponível"
        lines.append(
            f"| `{question_id}` | {old_abstention} | {new_status} / {new_abstention} | "
            f"{_citation_chunks(old)} | {_citation_chunks(current)} |"
        )

    for question_id, current in updated_by_id.items():
        old = baseline_by_id[question_id]
        lines.extend(
            [
                "",
                f"## `{question_id}` — {current.question}",
                "",
                f"- Resposta anterior: {old.generated_answer or 'indisponível'}",
                f"- Resposta atual: {current.generated_answer or 'indisponível'}",
                f"- Status atual: `{current.response_status}`; `abstained={str(current.abstained).lower()}`.",
                f"- Fontes recuperadas/enviadas: {_source_list(current.retrieved_sources)}",
                f"- Fontes citadas: {_source_list(current.cited_sources)}",
            ]
        )
        if current.judge_assessment:
            judge = current.judge_assessment
            lines.extend(
                [
                    f"- Juiz: correção {judge.correctness_score}/5; fidelidade {judge.faithfulness_score}/5; "
                    f"completude {judge.completeness_score}/5; citações {judge.citation_support_score}/5.",
                    f"- Justificativa de citações: {judge.citation_support_justification}",
                    f"- Citações desnecessárias apontadas: {'; '.join(judge.unnecessary_citations) or 'nenhuma'}",
                    f"- Afirmações não sustentadas: {'; '.join(judge.unsupported_claims) or 'nenhuma listada'}",
                ]
            )
        if old.judge_assessment:
            lines.append(
                f"- Juiz da Etapa 9: suporte de citacoes {old.judge_assessment.citation_support_score}/5; "
                f"desnecessarias: {'; '.join(old.judge_assessment.unnecessary_citations) or 'nenhuma listada'}."
            )
        lines.append("")

    manual_findings: list[str] = []
    refund = updated_by_id.get("refund-03")
    previous_refund = baseline_by_id.get("refund-03")
    if refund and previous_refund and {17, 33} <= set(refund.cited_chunks):
        prior_flags = (
            previous_refund.judge_assessment.unnecessary_citations
            if previous_refund.judge_assessment
            else []
        )
        current_flags = (
            refund.judge_assessment.unnecessary_citations if refund.judge_assessment else []
        )
        manual_findings.append(
            "`refund-03`: chunks 17 e 33 continuam citados juntos. "
            f"O juiz da Etapa 9 marcou {', '.join(prior_flags) or 'nenhuma fonte'} como redundante; "
            f"o juiz atual marcou {', '.join(current_flags) or 'nenhuma fonte'}. "
            "A instrucao para citar o conjunto minimo nao eliminou a redundancia nesta execucao."
        )

    shipping = updated_by_id.get("shipping-noanswer-01")
    if shipping and shipping.generated_answer:
        answer_lower = shipping.generated_answer.casefold()
        context_lower = " ".join(source.content for source in shipping.retrieved_sources).casefold()
        if "01311-000" in answer_lower and "jardins" in answer_lower and "jardins" not in context_lower:
            judge_missed_claim = (
                shipping.judge_assessment is not None
                and not shipping.judge_assessment.uses_external_knowledge
                and not shipping.judge_assessment.unsupported_claims
            )
            detail = (
                "O juiz nao sinalizou essa afirmacao nao sustentada."
                if judge_missed_claim
                else "Essa afirmacao nao esta sustentada pelo contexto."
            )
            manual_findings.append(
                "`shipping-noanswer-01`: a resposta associa o CEP 01311-000 ao bairro Jardins, "
                "informacao ausente dos chunks enviados. " + detail
            )

    if manual_findings:
        lines.extend(["## Revisao manual dos casos focalizados", "", *[f"- {finding}" for finding in manual_findings], ""])

    lines.extend(
        [
            "## Escopo das validações",
            "",
            "A validação determinística das referências verifica se os IDs citados existem no contexto enviado. "
            "Ela não comprova pertinência semântica nem necessidade da fonte. O juiz avalia suporte semântico "
            "heuristicamente, mas usou o mesmo modelo de geração e não constitui prova independente.",
            "A busca mantém os chunks retornados pelo RRF. Esta etapa ajusta a seleção explícita de citações "
            "pelo gerador; não removeu nem reindexou chunks no ChromaDB.",
            "",
        ]
    )
    return "\n".join(lines)


def render_reports(report: AnswerEvaluationReport) -> dict[str, str]:
    return {
        "answer_evaluation_summary.md": render_summary(report),
        "answer_evaluation_abstention.md": render_abstention(report),
        "answer_evaluation_quality.md": render_quality(report),
        "answer_evaluation_citations.md": render_citations(report),
        "answer_evaluation_questions.md": render_questions(report),
    }


def _workspace_path(path: str | Path) -> Path:
    selected = Path(path).expanduser()
    if not selected.is_absolute():
        selected = PROJECT_ROOT / selected
    selected = selected.resolve()
    try:
        selected.relative_to(PROJECT_ROOT.resolve())
    except ValueError as exc:
        raise ValueError("Relatórios de avaliação precisam ser gravados no workspace") from exc
    return selected


def write_reports(
    report: AnswerEvaluationReport,
    *,
    output_dir: str | Path = "docs",
    json_path: str | Path = "data/evaluation/answer_evaluation.json",
) -> tuple[list[Path], Path]:
    report_dir = _workspace_path(output_dir)
    report_dir.mkdir(parents=True, exist_ok=True)
    markdown_paths: list[Path] = []
    for filename, content in render_reports(report).items():
        path = report_dir / filename
        path.write_text(content, encoding="utf-8")
        markdown_paths.append(path)

    structured_path = write_checkpoint(report, _workspace_path(json_path))
    return markdown_paths, structured_path


def write_stage_9_1_comparison(
    baseline: AnswerEvaluationReport,
    updated: AnswerEvaluationReport,
    *,
    json_path: str | Path = "data/evaluation/answer_evaluation_stage_9_1.json",
    markdown_path: str | Path = "docs/answer_evaluation_stage_9_1.md",
) -> tuple[Path, Path]:
    structured = write_checkpoint(updated, _workspace_path(json_path))
    markdown = _workspace_path(markdown_path)
    markdown.parent.mkdir(parents=True, exist_ok=True)
    markdown.write_text(render_stage_9_1_comparison(baseline, updated), encoding="utf-8")
    return structured, markdown
