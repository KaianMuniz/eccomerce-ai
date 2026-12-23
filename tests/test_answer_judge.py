from __future__ import annotations

import json

import pytest

from app.evaluation.answers.judge import AnswerJudgeError, JUDGE_SYSTEM_PROMPT, OllamaAnswerJudge
from app.evaluation.answers.schemas import AnswerJudgeAssessment
from app.evaluation.schemas import DatasetQuestion
from app.generation.exceptions import GenerationTimeoutError
from app.rag.schemas import RAGAnswer, RAGContextSource, SourceReference


def dataset_question() -> DatasetQuestion:
    return DatasetQuestion(
        id="returns-01",
        question="Qual é o procedimento de devolução?",
        expected_answer="A política orienta contatar a loja e seguir as instruções recebidas.",
        expected_section="Devoluções",
        expected_source="policy.docx",
        expected_chunks=[4],
        supporting_excerpt=["contatar a loja e seguir as instruções"],
        answerable=True,
    )


def rag_answer() -> RAGAnswer:
    source = RAGContextSource(
        source_id="S1",
        source="policy.docx",
        chunk_index=4,
        section="Devoluções",
        document_type="docx",
        retrieval_score=0.03,
        metadata={"_hybrid": {"ranks": {"bm25": 1, "vector": 2}}},
        content="Para devolver, contate a loja e siga as instruções recebidas.",
    )
    return RAGAnswer(
        question="Qual é o procedimento de devolução?",
        answer="Contate a loja e siga as instruções recebidas.",
        references=[
            SourceReference(
                source_id="S1",
                source="policy.docx",
                chunk_index=4,
                section="Devoluções",
                document_type="docx",
                retrieval_score=0.03,
                metadata=source.metadata,
            )
        ],
        context_sources=[source],
        abstained=False,
        model="qwen-test",
        retrieval_strategy="Hybrid RRF",
    )


def judge_output() -> dict:
    return {
        "correctness_score": 5,
        "correctness_justification": "A resposta reproduz o procedimento esperado.",
        "faithfulness_score": 5,
        "faithfulness_justification": "As duas ações estão no chunk S1.",
        "completeness_score": 4,
        "completeness_justification": "O sentido principal está presente.",
        "citation_support_score": 5,
        "citation_support_justification": "S1 foi enviado e sustenta a resposta.",
        "uses_external_knowledge": False,
        "unsupported_claims": [],
        "omitted_expected_information": [],
        "unnecessary_citations": [],
        "summary": "Resposta correta e fundamentada.",
    }


class FakeGenerationService:
    model = "judge-model"

    def __init__(self, response: str | Exception) -> None:
        self.response = response
        self.calls: list[tuple[str, str, dict | None]] = []

    def chat(self, system_prompt: str, user_prompt: str, *, format_schema=None) -> str:
        self.calls.append((system_prompt, user_prompt, format_schema))
        if isinstance(self.response, Exception):
            raise self.response
        return self.response

    def close(self) -> None:
        pass


def test_judge_receives_expected_answer_generated_answer_and_context() -> None:
    service = FakeGenerationService(json.dumps(judge_output(), ensure_ascii=False))
    judge = OllamaAnswerJudge(service)

    assessment = judge.evaluate(dataset_question(), rag_answer())

    system_prompt, user_prompt, schema = service.calls[0]
    payload = json.loads(user_prompt)
    assert assessment.correctness_score == 5
    assert assessment.citation_support_score == 5
    assert "Não use conhecimento externo" in system_prompt
    assert payload["expected_answer_or_criteria"] == dataset_question().expected_answer
    assert payload["generated_answer"] == rag_answer().answer
    assert payload["context_sources_sent_to_generator"][0]["content"] == (
        "Para devolver, contate a loja e siga as instruções recebidas."
    )
    assert payload["sources_cited_by_generator"][0]["source_id"] == "S1"
    assert "metadata" not in payload["context_sources_sent_to_generator"][0]
    assert schema["type"] == "object"


def test_judge_rejects_invalid_scores_or_missing_justifications() -> None:
    invalid = judge_output()
    invalid["faithfulness_score"] = 8
    service = FakeGenerationService(json.dumps(invalid))

    with pytest.raises(AnswerJudgeError, match="formato estruturado"):
        OllamaAnswerJudge(service).evaluate(dataset_question(), rag_answer())


def test_judge_wraps_ollama_timeout_without_exposing_details() -> None:
    service = FakeGenerationService(GenerationTimeoutError("internal timeout detail"))

    with pytest.raises(AnswerJudgeError, match="não conseguiu avaliar") as error:
        OllamaAnswerJudge(service).evaluate(dataset_question(), rag_answer())

    assert "internal timeout detail" not in str(error.value)
