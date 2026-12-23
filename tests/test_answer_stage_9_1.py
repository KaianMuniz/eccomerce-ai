from __future__ import annotations

from app.evaluation.answers.metrics import calculate_answer_metrics
from app.evaluation.answers.report import render_stage_9_1_comparison
from app.evaluation.answers.run import default_evaluation_config
from app.evaluation.answers.schemas import AnswerEvaluationItem, AnswerEvaluationReport
from app.evaluation.answers.stage_9_1 import TARGET_QUESTION_IDS, select_stage_9_1_questions
from app.evaluation.loader import load_dataset
from app.rag.context import ContextBuilder
from app.rag.pipeline import RAGPipeline
from app.rag.schemas import SourceReference


class EmptyRetriever:
    strategy_description = "test"

    def search(self, query: str, top_k: int = 5):
        return []


class FakeGenerator:
    model = "generator-test"


class FakeJudge:
    model = "judge-test"


def test_stage_9_1_selects_only_the_four_unanswerable_questions_and_refund_03() -> None:
    selected = select_stage_9_1_questions(load_dataset())

    assert tuple(question.id for question in selected.questions) == TARGET_QUESTION_IDS
    assert len(selected.questions) == 5
    assert all(not question.answerable for question in selected.questions[:4])
    assert selected.questions[-1].id == "refund-03"
    assert selected.questions[-1].answerable is True


def test_stage_9_1_report_compares_refund_03_citations_without_claiming_semantic_proof() -> None:
    pipeline = RAGPipeline(EmptyRetriever(), FakeGenerator(), context_builder=ContextBuilder())
    config = default_evaluation_config(pipeline, FakeJudge())
    detailed = SourceReference(
        source_id="S1", source="Politicas.docx", chunk_index=17,
        section="13. REEMBOLSOS", retrieval_score=0.03,
    )
    annex = SourceReference(
        source_id="S2", source="Politicas.docx", chunk_index=33,
        section="ANEXO", retrieval_score=0.02,
    )
    baseline_item = AnswerEvaluationItem(
        question_id="refund-03",
        question="Qual prazo para processar o reembolso?",
        answerable=True,
        expected_answer="AtÃ© cinco dias Ãºteis.",
        expected_section="13. REEMBOLSOS",
        expected_chunks=[17],
        supporting_excerpt=["AtÃ© 5 dias Ãºteis"],
        generated_answer="O prazo Ã© de atÃ© cinco dias Ãºteis.",
        abstained=False,
        cited_sources=[detailed, annex],
        cited_chunks=[17, 33],
    )
    current_item = baseline_item.model_copy(
        update={"response_status": "answered"}
    )
    baseline = AnswerEvaluationReport(
        generated_at="baseline",
        dataset_source="Politicas.docx",
        config=config,
        metrics=calculate_answer_metrics([baseline_item]),
        questions=[baseline_item],
    )
    current = baseline.model_copy(
        update={
            "generated_at": "targeted",
            "metrics": calculate_answer_metrics([current_item]),
            "questions": [current_item],
        }
    )

    rendered = render_stage_9_1_comparison(baseline, current)

    assert "S1: chunk 17, S2: chunk 33" in rendered
    assert "| `refund-03` |" in rendered
    assert "answered /" in rendered
    assert "pertin" in rendered
    assert "chunks 17 e 33 continuam citados juntos" in rendered
