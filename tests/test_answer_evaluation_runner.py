from __future__ import annotations

from app.evaluation.answers.runner import ResumeStateError, evaluate_answer_dataset
from app.evaluation.answers.schemas import AnswerJudgeAssessment
from app.evaluation.schemas import DatasetChunking, DatasetQuestion, QADataset
from app.generation.exceptions import GenerationTimeoutError
from app.rag.context import ContextBuilder
from app.rag.schemas import RAGAnswer, RAGContextSource, SourceReference


def question(question_id: str, answerable: bool) -> DatasetQuestion:
    return DatasetQuestion(
        id=question_id,
        question=f"Pergunta {question_id}?",
        expected_answer="Resposta esperada." if answerable else "O documento não informa.",
        expected_section="Teste" if answerable else None,
        expected_source="policy.docx",
        expected_chunks=[0] if answerable else [],
        supporting_excerpt=["Trecho de suporte."] if answerable else [],
        answerable=answerable,
        unanswerable_detail=None if answerable else "detalhe ausente",
    )


def dataset() -> QADataset:
    return QADataset(
        dataset_version=1,
        source="policy.docx",
        chunking=DatasetChunking(chunk_size_chars=1000, overlap_chars=100),
        questions=[
            question("correct-answer", True),
            question("false-abstention", True),
            question("correct-abstention", False),
            question("missed-abstention", False),
            question("generation-error", True),
            question("judge-timeout", True),
        ],
    )


def assessment() -> AnswerJudgeAssessment:
    return AnswerJudgeAssessment(
        correctness_score=4,
        correctness_justification="A resposta corresponde ao critério.",
        faithfulness_score=4,
        faithfulness_justification="A evidência sustenta a resposta.",
        completeness_score=4,
        completeness_justification="Os itens principais estão presentes.",
        citation_support_score=4,
        citation_support_justification="A fonte enviada apoia a resposta.",
        uses_external_knowledge=False,
        unsupported_claims=[],
        omitted_expected_information=[],
        unnecessary_citations=[],
        summary="Avaliação simulada para teste.",
    )


class FakePipeline:
    model = "qwen3.5:4b"
    retrieval_top_k = 10
    retrieval_strategy = "Hybrid fake"
    context_builder = ContextBuilder(max_chunks=5, max_chars=2000)

    def __init__(self) -> None:
        self.calls: list[str] = []

    def answer(self, query: str) -> RAGAnswer:
        self.calls.append(query)
        if "generation-error" in query:
            raise GenerationTimeoutError("do not serialize this detail")
        no_evidence = "correct-abstention" in query or "false-abstention" in query
        abstained = "correct-abstention" in query or "false-abstention" in query
        source = RAGContextSource(
            source_id="S1",
            source="policy.docx",
            chunk_index=0,
            section="Teste",
            document_type="docx",
            retrieval_score=0.03,
            metadata={},
            content="Trecho de suporte.",
        )
        return RAGAnswer(
            question=query,
            answer="Não há informação suficiente." if abstained else "Resposta gerada.",
            references=[] if no_evidence or abstained else [
                SourceReference(
                    source_id="S1",
                    source="policy.docx",
                    chunk_index=0,
                    section="Teste",
                    document_type="docx",
                    retrieval_score=0.03,
                    metadata={},
                )
            ],
            context_sources=[] if no_evidence else [source],
            abstained=abstained,
            model="generator",
            retrieval_strategy=self.retrieval_strategy,
        )


class FakeJudge:
    model = "judge"

    def evaluate(self, item: DatasetQuestion, answer: RAGAnswer) -> AnswerJudgeAssessment:
        if item.id == "judge-timeout":
            raise GenerationTimeoutError("judge timeout internal detail")
        return assessment()


class FailOnceJudge(FakeJudge):
    def __init__(self, fail_id: str | None = None) -> None:
        self.fail_id = fail_id
        self.calls: list[str] = []

    def evaluate(self, item: DatasetQuestion, answer: RAGAnswer) -> AnswerJudgeAssessment:
        self.calls.append(item.id)
        if item.id == self.fail_id:
            raise GenerationTimeoutError("temporary judge timeout")
        return assessment()


def test_runner_evaluates_each_question_and_keeps_generation_and_judge_errors() -> None:
    progress: list[tuple[int, int, str]] = []

    report = evaluate_answer_dataset(
        dataset(),
        FakePipeline(),
        FakeJudge(),
        generated_at="2026-12-16T10:00:00-03:00",
        progress_callback=lambda index, total, item: progress.append((index, total, item.question_id)),
    )

    assert len(report.questions) == 6
    assert report.metrics.total_questions == 6
    assert report.metrics.completed_generations == 5
    assert report.metrics.generation_errors == 1
    assert report.metrics.completed_judgements == 4
    assert report.metrics.judge_errors == 1
    assert report.metrics.abstention_true_positive == 1
    assert report.metrics.abstention_false_positive == 1
    assert report.metrics.abstention_false_negative == 1
    assert report.metrics.abstention_true_negative == 2
    assert report.questions[4].generation_error == "GenerationTimeoutError"
    assert report.questions[4].generated_answer is None
    assert report.questions[5].judge_error == "GenerationTimeoutError"
    assert report.questions[5].generated_answer == "Resposta gerada."
    assert report.questions[0].retrieved_sources[0].content == "Trecho de suporte."
    assert progress[-1] == (6, 6, "judge-timeout")


def test_resume_preserves_completed_answers_and_retries_only_failed_judge() -> None:
    source_dataset = dataset().model_copy(
        update={"questions": [question("ready-a", True), question("judge-pending", True), question("ready-b", True)]}
    )
    first_pipeline = FakePipeline()
    first_judge = FailOnceJudge("judge-pending")
    first_report = evaluate_answer_dataset(source_dataset, first_pipeline, first_judge)
    assert first_report.metrics.completed_judgements == 2
    assert first_report.metrics.judge_errors == 1
    assert len(first_pipeline.calls) == 3

    retry_pipeline = FakePipeline()
    retry_judge = FailOnceJudge()
    checkpoints = []
    resumed = evaluate_answer_dataset(
        source_dataset,
        retry_pipeline,
        retry_judge,
        config=first_report.config,
        existing_report=first_report,
        checkpoint_callback=checkpoints.append,
    )

    assert retry_pipeline.calls == []
    assert retry_judge.calls == ["judge-pending"]
    assert resumed.metrics.completed_generations == 3
    assert resumed.metrics.completed_judgements == 3
    assert resumed.metrics.generation_errors == 0
    assert resumed.metrics.judge_errors == 0
    assert [item.question_id for item in resumed.questions] == ["ready-a", "judge-pending", "ready-b"]
    assert checkpoints
    # The checkpoint retains a completed result that appears after the retried item.
    assert [item.question_id for item in checkpoints[-1].questions] == [
        "ready-a",
        "judge-pending",
        "ready-b",
    ]


def test_resume_refuses_dataset_changes_without_running_model() -> None:
    source_dataset = dataset().model_copy(update={"questions": [question("ready", True)]})
    first_report = evaluate_answer_dataset(source_dataset, FakePipeline(), FakeJudge())
    changed_question = question("ready", True).model_copy(update={"expected_answer": "Alterada."})
    changed_dataset = source_dataset.model_copy(update={"questions": [changed_question]})
    pipeline = FakePipeline()

    try:
        evaluate_answer_dataset(
            changed_dataset,
            pipeline,
            FakeJudge(),
            config=first_report.config,
            existing_report=first_report,
        )
    except ResumeStateError as exc:
        assert "difere do dataset" in str(exc)
    else:
        raise AssertionError("Dataset alterado deveria impedir a retomada")
    assert pipeline.calls == []
