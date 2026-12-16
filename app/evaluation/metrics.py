from __future__ import annotations

from collections.abc import Iterable, Sequence

from app.evaluation.schemas import MetricSummary, QuestionMetrics, QuestionResult

EVALUATION_KS = (1, 3, 5)


def question_metrics(
    expected_chunks: set[int],
    retrieved_chunk_ids: Sequence[int],
) -> QuestionMetrics:
    if not expected_chunks:
        return QuestionMetrics()

    values: dict[str, float] = {}
    for k in EVALUATION_KS:
        top_ids = retrieved_chunk_ids[:k]
        relevant_count = len(expected_chunks.intersection(top_ids))
        values[f"recall_at_{k}"] = relevant_count / len(expected_chunks)
        values[f"precision_at_{k}"] = relevant_count / k

    first_relevant_rank = next(
        (rank for rank, chunk_id in enumerate(retrieved_chunk_ids, start=1) if chunk_id in expected_chunks),
        None,
    )
    values["reciprocal_rank"] = 1.0 / first_relevant_rank if first_relevant_rank else 0.0
    return QuestionMetrics(**values)


def summarize(results: Iterable[QuestionResult]) -> MetricSummary:
    answerable_results = [result for result in results if result.answerable]
    if not answerable_results:
        return MetricSummary(
            question_count=0,
            recall_at_1=None,
            recall_at_3=None,
            recall_at_5=None,
            precision_at_1=None,
            precision_at_3=None,
            precision_at_5=None,
            mrr=None,
            at_least_one_expected_found_at_5=0,
            all_expected_found_at_5=0,
        )

    metric_names = (
        "recall_at_1",
        "recall_at_3",
        "recall_at_5",
        "precision_at_1",
        "precision_at_3",
        "precision_at_5",
        "reciprocal_rank",
    )
    averages = {
        name: sum(getattr(result.metrics, name) or 0.0 for result in answerable_results)
        / len(answerable_results)
        for name in metric_names
    }
    return MetricSummary(
        question_count=len(answerable_results),
        recall_at_1=averages["recall_at_1"],
        recall_at_3=averages["recall_at_3"],
        recall_at_5=averages["recall_at_5"],
        precision_at_1=averages["precision_at_1"],
        precision_at_3=averages["precision_at_3"],
        precision_at_5=averages["precision_at_5"],
        mrr=averages["reciprocal_rank"],
        at_least_one_expected_found_at_5=sum(
            bool(result.expected_chunks and any(
                hit.chunk_index in result.expected_chunks for hit in result.retrieved[:5]
            ))
            for result in answerable_results
        ),
        all_expected_found_at_5=sum(
            bool(
                result.expected_chunks
                and set(result.expected_chunks).issubset(
                    {hit.chunk_index for hit in result.retrieved[:5]}
                )
            )
            for result in answerable_results
        ),
    )


def positions_for_expected(
    expected_chunks: Sequence[int],
    retrieved_chunk_ids: Sequence[int],
) -> dict[str, int | None]:
    rank_by_id = {chunk_id: rank for rank, chunk_id in enumerate(retrieved_chunk_ids, start=1)}
    return {str(chunk_id): rank_by_id.get(chunk_id) for chunk_id in expected_chunks}
