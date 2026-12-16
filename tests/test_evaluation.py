from pathlib import Path

import pytest

from app.evaluation.evaluate import evaluate_dataset
from app.evaluation.loader import (
    DEFAULT_CHUNKS_PATH,
    DEFAULT_DATASET_PATH,
    EvaluationInputError,
    load_chunks,
    load_dataset,
    validate_inputs,
)
from app.evaluation.metrics import question_metrics, summarize
from app.evaluation.report import render_report, write_report
from app.evaluation.retrieval import BM25LexicalRetriever
from app.evaluation.schemas import ChunkRecord, QuestionResult, RetrievedChunk


def test_loads_the_policy_dataset_and_real_ingestion_chunks() -> None:
    dataset = load_dataset()
    chunks = load_chunks()

    validate_inputs(dataset, chunks)

    assert len(dataset.questions) == 40
    assert chunks.chunk_count == 35
    assert dataset.source == chunks.source


def test_bm25_search_is_lexical_and_normalizes_case_and_accents() -> None:
    chunks = [
        ChunkRecord(
            source="policy.docx",
            section="Devoluções",
            chunk_index=0,
            content="Devolução do produto: solicite pelo canal de atendimento.",
            document_type="docx",
        ),
        ChunkRecord(
            source="policy.docx",
            section="Pagamento",
            chunk_index=1,
            content="Pagamento por Pix ou cartão de crédito.",
            document_type="docx",
        ),
    ]
    retriever = BM25LexicalRetriever(chunks)

    results = retriever.search("DEVOLUCAO atendimento", top_k=2)

    assert results[0].chunk_index == 0
    assert results[0].score > 0
    assert results[0].section == "Devoluções"
    assert retriever.search("palavra sem correspondência", top_k=2) == []


def test_metric_calculation_for_relevance_positions() -> None:
    metrics = question_metrics({2, 3}, [1, 3, 2, 4, 5])

    assert metrics.recall_at_1 == 0
    assert metrics.recall_at_3 == 1
    assert metrics.recall_at_5 == 1
    assert metrics.precision_at_1 == 0
    assert metrics.precision_at_3 == pytest.approx(2 / 3)
    assert metrics.precision_at_5 == pytest.approx(2 / 5)
    assert metrics.reciprocal_rank == 0.5


def test_top_five_summary_stays_at_five_even_when_more_results_are_available() -> None:
    retrieved = [
        RetrievedChunk(chunk_index=index, score=1.0, section="Entrega", content="regra")
        for index in [1, 2, 3, 4, 5, 6]
    ]
    result = QuestionResult(
        id="late-hit",
        question="prazo de entrega",
        answerable=True,
        expected_chunks=[6],
        retrieved=retrieved,
        expected_positions={"6": 6},
        all_expected_found=True,
        metrics=question_metrics({6}, [1, 2, 3, 4, 5, 6]),
    )

    summary = summarize([result])

    assert summary.at_least_one_expected_found_at_5 == 0
    assert summary.all_expected_found_at_5 == 0


def test_multiple_chunk_and_unanswerable_questions_are_reported_separately() -> None:
    dataset = load_dataset()
    chunks = load_chunks()
    validate_inputs(dataset, chunks)

    report = evaluate_dataset(dataset, chunks.chunks, generated_at="2026-12-14T12:00:00-03:00")

    assert report.total_questions == 40
    assert report.answerable_question_count == 36
    assert report.unanswerable_question_count == 4
    assert report.multiple_chunk_metrics.question_count == 2
    no_answer = next(
        result for result in report.question_results if result.id == "tracking-noanswer-01"
    )
    assert no_answer.answerable is False
    assert no_answer.expected_chunks == []
    assert no_answer.all_expected_found is None
    assert no_answer.metrics.recall_at_5 is None
    assert report.metrics.question_count == 36


def test_report_can_be_rendered_and_written(tmp_path: Path) -> None:
    dataset = load_dataset()
    chunks = load_chunks()
    report = evaluate_dataset(dataset, chunks.chunks, generated_at="2026-12-14T12:00:00-03:00")

    markdown = render_report(report, dataset)
    output = write_report(report, dataset, tmp_path / "retrieval_evaluation.md")

    assert output.is_file()
    assert output.read_text(encoding="utf-8") == markdown
    assert "Recall@1" in markdown
    assert "Precision@5" in markdown
    assert "Perguntas sem resposta documental" in markdown
    assert "tracking-noanswer-01" in markdown
    assert "regret-refund-01" in markdown
    assert "nem representa busca semântica" in markdown

    vector_report = report.model_copy(
        update={
            "strategy": (
                "Busca vetorial por distância cosseno em ChromaDB com embeddings locais do modelo "
                "Ollama qwen3-embedding:0.6b."
            )
        }
    )
    vector_markdown = render_report(vector_report, dataset)

    assert "proximidade vetorial não garante" in vector_markdown
    assert "chunks próximos no espaço dos embeddings" in vector_markdown
    assert "A busca lexical ainda pode retornar" not in vector_markdown
    assert "não simula embeddings" not in vector_markdown

    hybrid_report = report.model_copy(
        update={
            "strategy": (
                "Reciprocal Rank Fusion (RRF) de BM25 lexical e busca vetorial ChromaDB/Ollama; "
                "k=60, candidatos BM25=10, candidatos vetoriais=10. As pontuações originais não são somadas."
            )
        }
    )
    hybrid_markdown = render_report(hybrid_report, dataset)

    assert "RRF depende dos candidatos recuperados" in hybrid_markdown
    assert "não são somadas" in hybrid_markdown
    assert "A busca lexical ainda pode retornar" not in hybrid_markdown


def test_missing_dataset_and_chunk_files_raise_clear_errors(tmp_path: Path) -> None:
    missing_dataset = tmp_path / "missing-dataset.json"
    missing_chunks = tmp_path / "missing-chunks.json"

    with pytest.raises(EvaluationInputError, match="dataset.json"):
        load_dataset(missing_dataset)
    with pytest.raises(EvaluationInputError, match="chunks.json"):
        load_chunks(missing_chunks)


def test_default_inputs_point_to_project_files() -> None:
    assert DEFAULT_DATASET_PATH.is_file()
    assert DEFAULT_CHUNKS_PATH.is_file()
