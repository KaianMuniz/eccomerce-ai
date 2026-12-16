from __future__ import annotations

from typing import Any

from pydantic import BaseModel, ConfigDict, Field, model_validator


class DatasetChunking(BaseModel):
    chunk_size_chars: int = Field(gt=0)
    overlap_chars: int = Field(ge=0)
    chunk_index_base: int = 0


class DatasetQuestion(BaseModel):
    id: str = Field(min_length=1)
    question: str = Field(min_length=1)
    expected_answer: str = Field(min_length=1)
    expected_section: str | None
    expected_source: str = Field(min_length=1)
    expected_chunks: list[int]
    supporting_excerpt: list[str]
    answerable: bool
    chunk_assessment: dict[str, Any] | None = None
    unanswerable_detail: str | None = None

    @model_validator(mode="after")
    def check_answerability_fields(self) -> DatasetQuestion:
        if self.answerable and not self.expected_chunks:
            raise ValueError("Pergunta respondível precisa ter expected_chunks")
        if not self.answerable and self.expected_chunks:
            raise ValueError("Pergunta sem resposta documental não pode ter expected_chunks")
        if self.answerable and not self.supporting_excerpt:
            raise ValueError("Pergunta respondível precisa ter supporting_excerpt")
        if not self.answerable and not self.unanswerable_detail:
            raise ValueError("Pergunta sem resposta precisa descrever o detalhe ausente")
        if any(index < 0 for index in self.expected_chunks):
            raise ValueError("expected_chunks não pode conter índices negativos")
        return self


class QADataset(BaseModel):
    dataset_version: int = Field(ge=1)
    source: str = Field(min_length=1)
    chunking: DatasetChunking
    questions: list[DatasetQuestion] = Field(min_length=1)

    @model_validator(mode="after")
    def check_unique_question_ids(self) -> QADataset:
        ids = [question.id for question in self.questions]
        if len(ids) != len(set(ids)):
            raise ValueError("O dataset contém IDs de pergunta duplicados")
        return self


class ChunkRecord(BaseModel):
    model_config = ConfigDict(frozen=True)

    source: str
    section: str | None
    chunk_index: int = Field(ge=0)
    content: str = Field(min_length=1)
    document_type: str


class ChunkCollection(BaseModel):
    source: str
    document_type: str
    chunk_count: int = Field(ge=0)
    chunk_size_chars: int = Field(gt=0)
    overlap_chars: int = Field(ge=0)
    chunks: list[ChunkRecord]

    @model_validator(mode="after")
    def check_chunk_records(self) -> ChunkCollection:
        if self.chunk_count != len(self.chunks):
            raise ValueError("chunk_count não corresponde ao tamanho de chunks")
        if self.overlap_chars >= self.chunk_size_chars:
            raise ValueError("overlap_chars precisa ser menor que chunk_size_chars")
        indexes = [chunk.chunk_index for chunk in self.chunks]
        if len(indexes) != len(set(indexes)):
            raise ValueError("O arquivo contém chunk_index duplicado")
        if set(indexes) != set(range(self.chunk_count)):
            raise ValueError("Os chunk_index precisam ser sequenciais a partir de zero")
        if any(chunk.source != self.source for chunk in self.chunks):
            raise ValueError("A origem de um chunk diverge da origem do arquivo")
        return self


class RetrievedChunk(BaseModel):
    chunk_index: int
    score: float
    section: str | None
    content: str
    chunk_id: str | None = None
    source: str | None = None
    document_type: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)
    distance: float | None = None


class QuestionMetrics(BaseModel):
    recall_at_1: float | None = None
    recall_at_3: float | None = None
    recall_at_5: float | None = None
    precision_at_1: float | None = None
    precision_at_3: float | None = None
    precision_at_5: float | None = None
    reciprocal_rank: float | None = None


class QuestionResult(BaseModel):
    id: str
    question: str
    answerable: bool
    expected_section: str | None = None
    expected_chunks: list[int]
    retrieved: list[RetrievedChunk]
    expected_positions: dict[str, int | None]
    all_expected_found: bool | None
    metrics: QuestionMetrics


class MetricSummary(BaseModel):
    question_count: int
    recall_at_1: float | None
    recall_at_3: float | None
    recall_at_5: float | None
    precision_at_1: float | None
    precision_at_3: float | None
    precision_at_5: float | None
    mrr: float | None
    at_least_one_expected_found_at_5: int
    all_expected_found_at_5: int


class EvaluationReport(BaseModel):
    generated_at: str
    dataset_source: str
    chunk_count: int
    top_k: int
    strategy: str
    total_questions: int
    answerable_question_count: int
    unanswerable_question_count: int
    metrics: MetricSummary
    multiple_chunk_metrics: MetricSummary
    question_results: list[QuestionResult]
