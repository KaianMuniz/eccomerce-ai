from __future__ import annotations

import logging
import os
import tempfile
import time
from collections.abc import Callable
from datetime import datetime
from pathlib import Path
from typing import Protocol

from app.core.config import PROJECT_ROOT, settings
from app.evaluation.answers.metrics import calculate_answer_metrics
from app.evaluation.answers.schemas import (
    AnswerEvaluationConfig,
    AnswerEvaluationItem,
    AnswerEvaluationReport,
    AnswerJudgeAssessment,
)
from app.evaluation.answers.judge import JUDGE_RUBRIC_VERSION
from app.evaluation.schemas import DatasetQuestion, QADataset
from app.rag.pipeline import RAGPipeline
from app.rag.schemas import RAGAnswer

logger = logging.getLogger(__name__)


class AnswerJudge(Protocol):
    model: str

    def evaluate(self, question: DatasetQuestion, answer: RAGAnswer) -> AnswerJudgeAssessment: ...


class ResumeStateError(ValueError):
    """Existing checkpoint does not match this dataset or evaluation configuration."""


def _error_code(exc: Exception) -> str:
    """Keep reports useful without serializing exception details or stack traces."""
    return type(exc).__name__


def default_evaluation_config(
    pipeline: RAGPipeline,
    judge: AnswerJudge,
) -> AnswerEvaluationConfig:
    context_builder = pipeline.context_builder
    return AnswerEvaluationConfig(
        ollama_base_url=settings.ollama_base_url,
        embedding_model=settings.embedding_model,
        generation_model=settings.generation_model,
        generation_temperature=settings.generation_temperature,
        generation_max_tokens=settings.generation_max_tokens,
        generation_timeout_seconds=settings.generation_timeout_seconds,
        judge_model=judge.model,
        judge_temperature=settings.answer_judge_temperature,
        judge_max_tokens=settings.answer_judge_max_tokens,
        judge_timeout_seconds=settings.answer_judge_timeout_seconds,
        retrieval_top_k=pipeline.retrieval_top_k,
        retrieval_strategy=pipeline.retrieval_strategy,
        max_context_chunks=context_builder.max_chunks,
        max_context_chars=context_builder.max_chars,
        hybrid_rrf_k=settings.hybrid_rrf_k,
        hybrid_bm25_candidate_k=settings.hybrid_bm25_candidate_k,
        hybrid_vector_candidate_k=settings.hybrid_vector_candidate_k,
        judge_rubric_version=JUDGE_RUBRIC_VERSION,
    )


def _base_item(question: DatasetQuestion) -> dict:
    return {
        "question_id": question.id,
        "question": question.question,
        "answerable": question.answerable,
        "expected_answer": question.expected_answer,
        "expected_section": question.expected_section,
        "expected_chunks": question.expected_chunks,
        "supporting_excerpt": question.supporting_excerpt,
    }


def _question_identity(question: DatasetQuestion) -> tuple:
    return (
        question.id,
        question.question,
        question.answerable,
        question.expected_answer,
        question.expected_section,
        question.expected_chunks,
        question.supporting_excerpt,
    )


def _item_identity(item: AnswerEvaluationItem) -> tuple:
    return (
        item.question_id,
        item.question,
        item.answerable,
        item.expected_answer,
        item.expected_section,
        item.expected_chunks,
        item.supporting_excerpt,
    )


def _answer_from_checkpoint(item: AnswerEvaluationItem, pipeline: RAGPipeline) -> RAGAnswer:
    if item.generated_answer is None or item.abstained is None:
        raise ResumeStateError(f"Checkpoint não contém geração reaproveitável para {item.question_id!r}")
    return RAGAnswer(
        question=item.question,
        answer=item.generated_answer,
        references=item.cited_sources,
        context_sources=item.retrieved_sources,
        abstained=item.abstained,
        response_status=item.response_status
        or ("abstained" if item.abstained else "answered"),
        citation_validation_passed=item.citation_integrity_passed is not False,
        citation_validation_issue=item.citation_validation_issue,
        model=pipeline.model,
        retrieval_strategy=pipeline.retrieval_strategy,
    )


def write_checkpoint(report: AnswerEvaluationReport, path: str | Path) -> Path:
    """Atomically replace a JSON checkpoint, keeping the previous valid file on interruption."""
    destination = Path(path).expanduser()
    if not destination.is_absolute():
        destination = PROJECT_ROOT / destination
    destination = destination.resolve()
    try:
        destination.relative_to(PROJECT_ROOT.resolve())
    except ValueError as exc:
        raise ValueError("Checkpoint precisa permanecer dentro do workspace") from exc
    temporary_path: Path | None = None
    destination.parent.mkdir(parents=True, exist_ok=True)
    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            newline="\n",
            prefix=f".{destination.name}.",
            suffix=".tmp",
            dir=destination.parent,
            delete=False,
        ) as temporary:
            temporary.write(report.model_dump_json(indent=2))
            temporary.flush()
            os.fsync(temporary.fileno())
            temporary_path = Path(temporary.name)
        os.replace(temporary_path, destination)
    finally:
        if temporary_path is not None and temporary_path.exists():
            temporary_path.unlink()
    return destination


def evaluate_answer_dataset(
    dataset: QADataset,
    pipeline: RAGPipeline,
    judge: AnswerJudge,
    *,
    config: AnswerEvaluationConfig | None = None,
    existing_report: AnswerEvaluationReport | None = None,
    generated_at: str | None = None,
    progress_callback: Callable[[int, int, AnswerEvaluationItem], None] | None = None,
    checkpoint_callback: Callable[[AnswerEvaluationReport], None] | None = None,
) -> AnswerEvaluationReport:
    """Run every dataset question, preserving generation and judge errors per item."""
    selected_config = config or default_evaluation_config(pipeline, judge)
    previous_by_id: dict[str, AnswerEvaluationItem] = {}
    if existing_report is not None:
        if existing_report.dataset_source != dataset.source:
            raise ResumeStateError("Checkpoint pertence a outra fonte/dataset")
        if existing_report.config.model_dump() != selected_config.model_dump():
            raise ResumeStateError(
                "A configuração atual diverge do checkpoint; não vou misturar execuções nem substituir resultados."
            )
        previous_by_id = {item.question_id: item for item in existing_report.questions}
        if len(previous_by_id) != len(existing_report.questions):
            raise ResumeStateError("Checkpoint contém IDs de pergunta duplicados")
        dataset_by_id = {question.id: question for question in dataset.questions}
        if set(previous_by_id) - set(dataset_by_id):
            raise ResumeStateError("Checkpoint contém perguntas que não existem no dataset atual")
        for question_id, previous in previous_by_id.items():
            if _item_identity(previous) != _question_identity(dataset_by_id[question_id]):
                raise ResumeStateError(
                    f"Pergunta {question_id!r} difere do dataset; checkpoint preservado sem alterações"
                )

    result_by_id = dict(previous_by_id)
    evaluated: list[AnswerEvaluationItem] = []
    has_pending = any(
        question.id not in previous_by_id
        or previous_by_id[question.id].generated_answer is None
        or previous_by_id[question.id].abstained is None
        or previous_by_id[question.id].judge_assessment is None
        for question in dataset.questions
    )
    run_timestamp = generated_at or (
        datetime.now().astimezone().isoformat(timespec="seconds")
        if has_pending or existing_report is None
        else existing_report.generated_at
    )

    def save_checkpoint() -> None:
        if checkpoint_callback is None:
            return
        snapshot = [result_by_id[q.id] for q in dataset.questions if q.id in result_by_id]
        checkpoint_callback(
            AnswerEvaluationReport(
                generated_at=run_timestamp,
                dataset_source=dataset.source,
                config=selected_config,
                metrics=calculate_answer_metrics(snapshot),
                questions=snapshot,
            )
        )

    for index, question in enumerate(dataset.questions, start=1):
        previous = previous_by_id.get(question.id)
        if (
            previous is not None
            and previous.generated_answer is not None
            and previous.abstained is not None
            and previous.judge_assessment is not None
        ):
            # Completed generated and judged results are immutable during resume.
            item = previous
            result_by_id[question.id] = item
            if progress_callback:
                progress_callback(index, len(dataset.questions), item)
            continue

        if previous is not None and previous.generated_answer is not None and previous.abstained is not None:
            # Retry only the judge; keep generation text, chunks, citations and timings.
            answer = _answer_from_checkpoint(previous, pipeline)
            generation_duration = previous.generation_seconds or 0.0
        else:
            generation_started = time.perf_counter()
            try:
                answer = pipeline.answer(question.question)
            except Exception as exc:
                duration = time.perf_counter() - generation_started
                logger.error("Geração falhou para %s (%s)", question.id, type(exc).__name__)
                item = AnswerEvaluationItem(
                    **_base_item(question),
                    generation_seconds=duration,
                    generation_error=_error_code(exc),
                )
                result_by_id[question.id] = item
                save_checkpoint()
                if progress_callback:
                    progress_callback(index, len(dataset.questions), item)
                continue
            generation_duration = time.perf_counter() - generation_started

        sent_by_id = {source.source_id: source for source in answer.context_sources}
        citation_integrity = answer.citation_validation_passed and all(
            cited.source_id in sent_by_id for cited in answer.references
        )
        base = {
            **_base_item(question),
            "generated_answer": answer.answer,
            "abstained": answer.abstained,
            "response_status": answer.response_status,
            "retrieved_sources": answer.context_sources,
            "cited_sources": answer.references,
            "cited_chunks": [source.chunk_index for source in answer.references],
            "citation_integrity_passed": citation_integrity,
            "citation_validation_issue": answer.citation_validation_issue,
            "generation_seconds": generation_duration,
        }

        judge_started = time.perf_counter()
        try:
            assessment = judge.evaluate(question, answer)
            item = AnswerEvaluationItem(
                **base,
                judge_seconds=time.perf_counter() - judge_started,
                judge_assessment=assessment,
            )
        except Exception as exc:
            judge_duration = time.perf_counter() - judge_started
            logger.error("Juiz falhou para %s (%s)", question.id, type(exc).__name__)
            item = AnswerEvaluationItem(
                **base,
                judge_seconds=judge_duration,
                judge_error=_error_code(exc),
            )
        result_by_id[question.id] = item
        save_checkpoint()
        if progress_callback:
            progress_callback(index, len(dataset.questions), item)

    evaluated = [result_by_id[question.id] for question in dataset.questions]

    return AnswerEvaluationReport(
        generated_at=run_timestamp,
        dataset_source=dataset.source,
        config=selected_config,
        metrics=calculate_answer_metrics(evaluated),
        questions=evaluated,
    )
