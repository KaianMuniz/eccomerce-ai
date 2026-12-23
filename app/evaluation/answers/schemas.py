from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.rag.schemas import RAGContextSource, SourceReference


class AnswerJudgeAssessment(BaseModel):
    model_config = ConfigDict(extra="forbid")

    correctness_score: int = Field(ge=1, le=5)
    correctness_justification: str = Field(min_length=1)
    faithfulness_score: int = Field(ge=1, le=5)
    faithfulness_justification: str = Field(min_length=1)
    completeness_score: int = Field(ge=1, le=5)
    completeness_justification: str = Field(min_length=1)
    citation_support_score: int = Field(ge=1, le=5)
    citation_support_justification: str = Field(min_length=1)
    uses_external_knowledge: bool
    unsupported_claims: list[str]
    omitted_expected_information: list[str]
    unnecessary_citations: list[str]
    summary: str = Field(min_length=1)

    @field_validator(
        "correctness_justification",
        "faithfulness_justification",
        "completeness_justification",
        "citation_support_justification",
        "summary",
    )
    @classmethod
    def explanations_must_not_be_blank(cls, value: str) -> str:
        normalized = value.strip()
        if not normalized:
            raise ValueError("A justificativa não pode ficar vazia")
        return normalized


class AnswerEvaluationItem(BaseModel):
    question_id: str
    question: str
    answerable: bool
    expected_answer: str
    expected_section: str | None
    expected_chunks: list[int]
    supporting_excerpt: list[str]
    generated_answer: str | None = None
    abstained: bool | None = None
    response_status: Literal["answered", "partial", "abstained"] | None = None
    retrieved_sources: list[RAGContextSource] = Field(default_factory=list)
    cited_sources: list[SourceReference] = Field(default_factory=list)
    cited_chunks: list[int] = Field(default_factory=list)
    citation_integrity_passed: bool | None = None
    citation_validation_issue: str | None = None
    generation_seconds: float | None = Field(default=None, ge=0)
    judge_seconds: float | None = Field(default=None, ge=0)
    judge_assessment: AnswerJudgeAssessment | None = None
    generation_error: str | None = None
    judge_error: str | None = None


class AnswerEvaluationConfig(BaseModel):
    ollama_base_url: str
    embedding_model: str
    generation_model: str
    generation_temperature: float
    generation_max_tokens: int
    generation_timeout_seconds: float
    judge_model: str
    judge_temperature: float
    judge_max_tokens: int
    judge_timeout_seconds: float
    retrieval_top_k: int
    retrieval_strategy: str
    max_context_chunks: int
    max_context_chars: int
    hybrid_rrf_k: int
    hybrid_bm25_candidate_k: int
    hybrid_vector_candidate_k: int
    abstention_positive_class: str = "pergunta sem resposta documental; previsão positiva = modelo se abstém"
    judge_rubric_version: str = "1.0"


class AnswerEvaluationMetrics(BaseModel):
    total_questions: int
    completed_generations: int
    generation_errors: int
    completed_judgements: int
    judge_errors: int
    answerable_questions: int
    unanswerable_questions: int
    grounded_answer_count: int = 0
    partial_answer_count: int = 0
    explicit_abstention_count: int = 0
    abstention_true_positive: int
    abstention_false_positive: int
    abstention_false_negative: int
    abstention_true_negative: int
    abstention_precision: float | None
    abstention_recall: float | None
    abstention_f1: float | None
    abstention_accuracy: float | None
    answer_coverage_on_answerable: float | None
    citation_validation_failures: int
    answered_without_citations: int
    cited_reference_count: int
    valid_cited_reference_count: int
    cited_reference_integrity_rate: float | None
    mean_correctness_score: float | None
    mean_faithfulness_score: float | None
    mean_completeness_score: float | None
    mean_citation_support_score: float | None
    external_knowledge_flag_count: int
    unsupported_claim_count: int
    omitted_expected_information_count: int
    unnecessary_citation_count: int
    mean_generation_seconds: float | None
    mean_judge_seconds: float | None


class AnswerEvaluationReport(BaseModel):
    generated_at: str
    dataset_source: str
    config: AnswerEvaluationConfig
    metrics: AnswerEvaluationMetrics
    questions: list[AnswerEvaluationItem]
