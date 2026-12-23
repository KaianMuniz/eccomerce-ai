from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


class RAGQuery(BaseModel):
    question: str = Field(min_length=1, max_length=4000)

    @field_validator("question")
    @classmethod
    def question_must_not_be_blank(cls, value: str) -> str:
        normalized = value.strip()
        if not normalized:
            raise ValueError("A pergunta não pode ficar vazia")
        return normalized


class SourceReference(BaseModel):
    model_config = ConfigDict(frozen=True)

    source_id: str = Field(pattern=r"^S[1-9][0-9]*$")
    source: str = Field(min_length=1)
    chunk_index: int = Field(ge=0)
    section: str | None = None
    document_type: str | None = None
    retrieval_score: float
    metadata: dict[str, Any] = Field(default_factory=dict)


class RAGContextSource(SourceReference):
    content: str = Field(min_length=1)


class RAGContext(BaseModel):
    text: str
    sources: list[RAGContextSource]
    character_count: int = Field(ge=0)


class RAGAnswer(BaseModel):
    question: str
    answer: str = Field(min_length=1)
    references: list[SourceReference]
    context_sources: list[RAGContextSource] = Field(default_factory=list, exclude=True)
    abstained: bool
    response_status: Literal["answered", "partial", "abstained"] | None = None
    citation_validation_passed: bool = True
    citation_validation_issue: str | None = None
    model: str
    retrieval_strategy: str


class VectorRecord(BaseModel):
    model_config = ConfigDict(frozen=True)

    id: str = Field(min_length=1)
    document: str = Field(min_length=1)
    embedding: list[float] = Field(min_length=1)
    metadata: dict[str, str | int | float | bool]


class StoredVectorRecord(BaseModel):
    model_config = ConfigDict(frozen=True)

    id: str
    document: str
    embedding: list[float]
    metadata: dict[str, Any]


class IndexingSummary(BaseModel):
    source: str
    processed_count: int = Field(ge=0)
    added_count: int = Field(ge=0)
    updated_count: int = Field(ge=0)
    ignored_count: int = Field(ge=0)
    removed_count: int = Field(ge=0)
    total_count: int = Field(ge=0)
    embedding_model: str
    embedding_dimension: int = Field(gt=0)
