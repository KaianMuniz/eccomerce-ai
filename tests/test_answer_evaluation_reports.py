from __future__ import annotations

from pathlib import Path

from app.core.config import Settings
from app.evaluation.answers.metrics import calculate_answer_metrics
from app.evaluation.answers.report import render_reports, write_reports
from app.evaluation.answers.runner import default_evaluation_config
from app.evaluation.answers.schemas import (
    AnswerEvaluationItem,
    AnswerEvaluationReport,
    AnswerJudgeAssessment,
)
from app.evaluation.schemas import DatasetChunking, DatasetQuestion, QADataset
from app.rag.context import ContextBuilder
from app.rag.pipeline import RAGPipeline


class EmptyRetriever:
    strategy_description = "Hybrid fake"

    def search(self, query: str, top_k: int = 5):
        return []


class FakeGenerator:
    model = "qwen3.5:4b"

    def chat(self, system_prompt: str, user_prompt: str, *, format_schema=None) -> str:
        return "{}"


class FakeJudge:
    model = "qwen3.5:4b"


def make_report() -> AnswerEvaluationReport:
    pipeline = RAGPipeline(EmptyRetriever(), FakeGenerator(), context_builder=ContextBuilder())
    config = default_evaluation_config(pipeline, FakeJudge())
    item = AnswerEvaluationItem(
        question_id="no-answer",
        question="Qual dado não informado?",
        answerable=False,
        expected_answer="O documento não informa esse dado.",
        expected_section=None,
        expected_chunks=[],
        supporting_excerpt=[],
        generated_answer="Não há informação suficiente.",
        abstained=True,
        citation_integrity_passed=True,
        generation_seconds=0.2,
    )
    return AnswerEvaluationReport(
        generated_at="2026-12-16T10:00:00-03:00",
        dataset_source="policy.docx",
        config=config,
        metrics=calculate_answer_metrics([item]),
        questions=[item],
    )


def test_reports_have_separate_sections_and_note_same_model_limitations() -> None:
    report = make_report()

    rendered = render_reports(report)

    assert set(rendered) == {
        "answer_evaluation_summary.md",
        "answer_evaluation_abstention.md",
        "answer_evaluation_quality.md",
        "answer_evaluation_citations.md",
        "answer_evaluation_questions.md",
    }
    assert "viés de autoavaliação" in rendered["answer_evaluation_summary.md"]
    assert "Classe positiva real" in rendered["answer_evaluation_abstention.md"]
    assert "não prova que o chunk sustenta a resposta" in rendered["answer_evaluation_citations.md"]
    assert "`no-answer`" in rendered["answer_evaluation_questions.md"]


def test_write_reports_stays_within_configured_workspace_root(tmp_path: Path, monkeypatch) -> None:
    import app.evaluation.answers.report as report_module

    monkeypatch.setattr(report_module, "PROJECT_ROOT", tmp_path)
    markdown_paths, json_path = write_reports(
        make_report(),
        output_dir="docs/evaluation",
        json_path="data/evaluation/results.json",
    )

    assert len(markdown_paths) == 5
    assert all(path.is_file() for path in markdown_paths)
    assert json_path.is_file()
    assert '"question_id": "no-answer"' in json_path.read_text(encoding="utf-8")


def test_checkpoint_is_atomic_and_rejects_paths_outside_workspace(tmp_path: Path, monkeypatch) -> None:
    import app.evaluation.answers.runner as runner_module

    monkeypatch.setattr(runner_module, "PROJECT_ROOT", tmp_path)
    destination = tmp_path / "data" / "evaluation.json"
    written = runner_module.write_checkpoint(make_report(), "data/evaluation.json")

    assert written == destination
    assert destination.is_file()
    assert not list(destination.parent.glob("*.tmp"))
    try:
        runner_module.write_checkpoint(make_report(), tmp_path.parent / "outside.json")
    except ValueError as exc:
        assert "dentro do workspace" in str(exc)
    else:
        raise AssertionError("Checkpoint fora da raiz deve ser recusado")


def test_quality_report_says_when_every_judge_score_is_maximal_and_tied() -> None:
    report = make_report()
    item = report.questions[0].model_copy(
        update={
            "judge_assessment": AnswerJudgeAssessment(
                correctness_score=5,
                correctness_justification="Corresponde ao critério.",
                faithfulness_score=5,
                faithfulness_justification="É sustentada pelo contexto.",
                completeness_score=5,
                completeness_justification="Não omite informação esperada.",
                citation_support_score=5,
                citation_support_justification="A fonte sustenta a afirmação.",
                uses_external_knowledge=False,
                unsupported_claims=[],
                omitted_expected_information=[],
                unnecessary_citations=[],
                summary="Resposta sustentada.",
            )
        }
    )
    report = report.model_copy(
        update={
            "questions": [item],
            "metrics": calculate_answer_metrics([item]),
        }
    )

    quality = render_reports(report)["answer_evaluation_quality.md"]

    assert "empataram na pontuação máxima de 20/20" in quality
    assert "não diferenciou respostas" in quality
