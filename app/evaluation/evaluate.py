from __future__ import annotations

from datetime import datetime
from typing import Sequence

from app.evaluation.metrics import EVALUATION_KS, positions_for_expected, question_metrics, summarize
from app.evaluation.schemas import (
    ChunkRecord,
    DatasetQuestion,
    EvaluationReport,
    MetricSummary,
    QADataset,
    QuestionResult,
)
from app.evaluation.retrieval import BM25LexicalRetriever, Retriever

STRATEGY_DESCRIPTION = (
    "BM25 lexical local (k1=1.5, b=0.75): tokeniza palavras, normaliza caixa e acentos, remove uma lista curta "
    "de stopwords em português e ranqueia por frequência/informatividade dos termos. "
    "Não usa embeddings nem representa busca semântica."
)


def _evaluate_question(
    question: DatasetQuestion,
    retriever: Retriever,
    top_k: int,
) -> QuestionResult:
    retrieved = retriever.search(question.question, top_k=top_k)
    retrieved_ids = [hit.chunk_index for hit in retrieved]
    expected = set(question.expected_chunks)
    metrics = question_metrics(expected, retrieved_ids)
    positions = positions_for_expected(question.expected_chunks, retrieved_ids)
    all_expected_found = (
        all(position is not None and position <= top_k for position in positions.values())
        if question.answerable
        else None
    )
    return QuestionResult(
        id=question.id,
        question=question.question,
        answerable=question.answerable,
        expected_section=question.expected_section,
        expected_chunks=question.expected_chunks,
        retrieved=retrieved,
        expected_positions=positions,
        all_expected_found=all_expected_found,
        metrics=metrics,
    )


def evaluate_dataset(
    dataset: QADataset,
    chunks: Sequence[ChunkRecord],
    *,
    top_k: int = 5,
    retriever: Retriever | None = None,
    generated_at: str | None = None,
) -> EvaluationReport:
    if top_k < max(EVALUATION_KS):
        raise ValueError("top_k precisa ser pelo menos 5 para calcular Recall@5 e Precision@5")
    selected_retriever = retriever or BM25LexicalRetriever(chunks)
    results = [
        _evaluate_question(question, selected_retriever, top_k)
        for question in dataset.questions
    ]
    answerable = [result for result in results if result.answerable]
    multi_chunk = [result for result in answerable if len(result.expected_chunks) > 1]
    return EvaluationReport(
        generated_at=generated_at or datetime.now().astimezone().isoformat(timespec="seconds"),
        dataset_source=dataset.source,
        chunk_count=len(chunks),
        top_k=top_k,
        strategy=getattr(selected_retriever, "strategy_description", STRATEGY_DESCRIPTION),
        total_questions=len(results),
        answerable_question_count=len(answerable),
        unanswerable_question_count=len(results) - len(answerable),
        metrics=summarize(answerable),
        multiple_chunk_metrics=summarize(multi_chunk),
        question_results=results,
    )


def find_matching_dataset_question(dataset: QADataset, text: str) -> DatasetQuestion | None:
    normalize = lambda value: " ".join(value.casefold().split())
    normalized_query = normalize(text)
    return next(
        (question for question in dataset.questions if normalize(question.question) == normalized_query),
        None,
    )
