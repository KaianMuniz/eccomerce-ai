from __future__ import annotations

from collections.abc import Iterable

from app.evaluation.answers.schemas import AnswerEvaluationItem, AnswerEvaluationMetrics


def _mean(values: list[float]) -> float | None:
    return sum(values) / len(values) if values else None


def _ratio(numerator: int, denominator: int) -> float | None:
    return numerator / denominator if denominator else None


def calculate_answer_metrics(
    items: Iterable[AnswerEvaluationItem],
) -> AnswerEvaluationMetrics:
    results = list(items)
    generated = [item for item in results if item.generated_answer is not None and item.abstained is not None]
    judged = [item for item in generated if item.judge_assessment is not None]
    answerable = [item for item in results if item.answerable]
    unanswerable = [item for item in results if not item.answerable]

    # Positive class means "the document cannot answer". A positive prediction
    # means the RAG pipeline abstained. Technical errors are excluded.
    true_positive = sum(not item.answerable and item.abstained is True for item in generated)
    false_positive = sum(item.answerable and item.abstained is True for item in generated)
    false_negative = sum(not item.answerable and item.abstained is False for item in generated)
    true_negative = sum(item.answerable and item.abstained is False for item in generated)
    precision = _ratio(true_positive, true_positive + false_positive)
    recall = _ratio(true_positive, true_positive + false_negative)
    f1 = (
        None
        if precision is None or recall is None
        else 2 * precision * recall / (precision + recall)
        if precision + recall > 0
        else 0.0
    )

    citation_items = [item for item in generated if item.citation_integrity_passed is not None]
    all_cited = [reference for item in generated for reference in item.cited_sources]
    valid_cited = [
        reference
        for item in generated
        for reference in item.cited_sources
        if reference.source_id in {source.source_id for source in item.retrieved_sources}
    ]

    def judge_scores(name: str) -> list[float]:
        return [float(getattr(item.judge_assessment, name)) for item in judged]

    generation_times = [item.generation_seconds for item in generated if item.generation_seconds is not None]
    judge_times = [item.judge_seconds for item in judged if item.judge_seconds is not None]

    return AnswerEvaluationMetrics(
        total_questions=len(results),
        completed_generations=len(generated),
        generation_errors=sum(item.generation_error is not None for item in results),
        completed_judgements=len(judged),
        judge_errors=sum(item.judge_error is not None for item in results),
        answerable_questions=len(answerable),
        unanswerable_questions=len(unanswerable),
        grounded_answer_count=sum(item.response_status == "answered" for item in generated),
        partial_answer_count=sum(item.response_status == "partial" for item in generated),
        explicit_abstention_count=sum(item.response_status == "abstained" for item in generated),
        abstention_true_positive=true_positive,
        abstention_false_positive=false_positive,
        abstention_false_negative=false_negative,
        abstention_true_negative=true_negative,
        abstention_precision=precision,
        abstention_recall=recall,
        abstention_f1=f1,
        abstention_accuracy=_ratio(true_positive + true_negative, len(generated)),
        answer_coverage_on_answerable=_ratio(
            sum(item.abstained is False for item in generated if item.answerable),
            sum(item.answerable for item in generated),
        ),
        citation_validation_failures=sum(
            item.citation_integrity_passed is False for item in citation_items
        ),
        answered_without_citations=sum(
            item.abstained is False and not item.cited_sources for item in generated
        ),
        cited_reference_count=len(all_cited),
        valid_cited_reference_count=len(valid_cited),
        cited_reference_integrity_rate=_ratio(len(valid_cited), len(all_cited)),
        mean_correctness_score=_mean(judge_scores("correctness_score")),
        mean_faithfulness_score=_mean(judge_scores("faithfulness_score")),
        mean_completeness_score=_mean(judge_scores("completeness_score")),
        mean_citation_support_score=_mean(judge_scores("citation_support_score")),
        external_knowledge_flag_count=sum(
            item.judge_assessment.uses_external_knowledge for item in judged
        ),
        unsupported_claim_count=sum(
            len(item.judge_assessment.unsupported_claims) for item in judged
        ),
        omitted_expected_information_count=sum(
            len(item.judge_assessment.omitted_expected_information) for item in judged
        ),
        unnecessary_citation_count=sum(
            len(item.judge_assessment.unnecessary_citations) for item in judged
        ),
        mean_generation_seconds=_mean([float(value) for value in generation_times]),
        mean_judge_seconds=_mean([float(value) for value in judge_times]),
    )
