from __future__ import annotations

from app.evaluation.answers.metrics import calculate_answer_metrics
from app.evaluation.answers.schemas import AnswerEvaluationItem, AnswerJudgeAssessment
from app.rag.schemas import RAGContextSource, SourceReference


def assessment(score: int = 4) -> AnswerJudgeAssessment:
    return AnswerJudgeAssessment(
        correctness_score=score,
        correctness_justification="Compara os fatos ao critério.",
        faithfulness_score=score,
        faithfulness_justification="As afirmações estão no contexto.",
        completeness_score=score,
        completeness_justification="Inclui os elementos esperados.",
        citation_support_score=score,
        citation_support_justification="A fonte citada sustenta a resposta.",
        uses_external_knowledge=False,
        unsupported_claims=[],
        omitted_expected_information=[],
        unnecessary_citations=[],
        summary="Resposta consistente com as evidências.",
    )


def item(
    question_id: str,
    *,
    answerable: bool,
    abstained: bool,
    cited: bool = True,
    judge: AnswerJudgeAssessment | None = None,
) -> AnswerEvaluationItem:
    context = RAGContextSource(
        source_id="S1",
        source="policy.docx",
        chunk_index=3,
        section="Entrega",
        document_type="docx",
        retrieval_score=0.3,
        metadata={},
        content="Trecho de evidência.",
    )
    references = [
        SourceReference(
            source_id="S1" if question_id != "invalid-citation" else "S9",
            source="policy.docx",
            chunk_index=3,
            section="Entrega",
            document_type="docx",
            retrieval_score=0.3,
            metadata={},
        )
    ] if cited else []
    return AnswerEvaluationItem(
        question_id=question_id,
        question="Pergunta?",
        answerable=answerable,
        expected_answer="Resposta esperada.",
        expected_section="Entrega",
        expected_chunks=[3] if answerable else [],
        supporting_excerpt=["Trecho de evidência."] if answerable else [],
        generated_answer="Não há informação suficiente." if abstained else "Resposta gerada.",
        abstained=abstained,
        retrieved_sources=[context],
        cited_sources=references,
        cited_chunks=[reference.chunk_index for reference in references],
        citation_integrity_passed=question_id != "invalid-citation",
        generation_seconds=1.0,
        judge_seconds=0.5 if judge else None,
        judge_assessment=judge,
    )


def test_abstention_precision_recall_f1_use_no_answer_as_positive_class() -> None:
    results = [
        item("tn", answerable=True, abstained=False, judge=assessment(5)),
        item("fp", answerable=True, abstained=True, cited=False, judge=assessment(3)),
        item("tp", answerable=False, abstained=True, cited=False, judge=assessment(5)),
        item("fn", answerable=False, abstained=False, judge=assessment(1)),
    ]

    metrics = calculate_answer_metrics(results)

    assert metrics.abstention_true_positive == 1
    assert metrics.abstention_false_positive == 1
    assert metrics.abstention_false_negative == 1
    assert metrics.abstention_true_negative == 1
    assert metrics.abstention_precision == 0.5
    assert metrics.abstention_recall == 0.5
    assert metrics.abstention_f1 == 0.5
    assert metrics.abstention_accuracy == 0.5
    assert metrics.answer_coverage_on_answerable == 0.5
    assert metrics.mean_correctness_score == 3.5


def test_citation_integrity_is_measured_against_sources_sent_to_generator() -> None:
    metrics = calculate_answer_metrics(
        [
            item("valid", answerable=True, abstained=False),
            item("invalid-citation", answerable=True, abstained=False),
        ]
    )

    assert metrics.cited_reference_count == 2
    assert metrics.valid_cited_reference_count == 1
    assert metrics.cited_reference_integrity_rate == 0.5
    assert metrics.citation_validation_failures == 1


def test_generation_and_judge_errors_are_not_scored_as_abstention_predictions() -> None:
    error = AnswerEvaluationItem(
        question_id="error",
        question="Pergunta?",
        answerable=False,
        expected_answer="Não informado.",
        expected_section=None,
        expected_chunks=[],
        supporting_excerpt=[],
        generation_error="GenerationTimeoutError",
    )
    metrics = calculate_answer_metrics([item("tp", answerable=False, abstained=True), error])

    assert metrics.total_questions == 2
    assert metrics.generation_errors == 1
    assert metrics.completed_generations == 1
    assert metrics.abstention_true_positive == 1
    assert metrics.abstention_precision == 1.0
    assert metrics.abstention_recall == 1.0
