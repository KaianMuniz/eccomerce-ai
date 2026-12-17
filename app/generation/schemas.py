from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class ChatMessage(BaseModel):
    model_config = ConfigDict(extra="forbid")

    role: Literal["system", "user", "assistant"]
    content: str = Field(min_length=1)

    @field_validator("content")
    @classmethod
    def content_must_not_be_blank(cls, value: str) -> str:
        normalized = value.strip()
        if not normalized:
            raise ValueError("A mensagem não pode ficar vazia")
        return normalized


class OllamaChatMessage(BaseModel):
    role: Literal["assistant"]
    content: str = Field(min_length=1)

    @field_validator("content")
    @classmethod
    def content_must_not_be_blank(cls, value: str) -> str:
        normalized = value.strip()
        if not normalized:
            raise ValueError("O Ollama retornou conteúdo vazio")
        return normalized


class OllamaChatResponse(BaseModel):
    model_config = ConfigDict(extra="ignore")

    model: str = Field(min_length=1)
    message: OllamaChatMessage
    done: bool


class StructuredRAGOutput(BaseModel):
    """Contrato estruturado esperado do modelo; IDs ainda são validados pelo pipeline."""

    model_config = ConfigDict(extra="forbid")

    answer: str = Field(
        min_length=1,
        description="Resposta concisa em português brasileiro, fundamentada no contexto.",
    )
    source_ids: list[str] = Field(
        description="IDs das fontes do contexto que sustentam a resposta; lista vazia ao abster-se.",
    )
    abstained: bool = Field(
        description="True quando o contexto não sustenta uma resposta suficiente.",
    )

    @field_validator("answer")
    @classmethod
    def answer_must_not_be_blank(cls, value: str) -> str:
        normalized = value.strip()
        if not normalized:
            raise ValueError("A resposta não pode ficar vazia")
        return normalized

    @field_validator("source_ids")
    @classmethod
    def source_ids_must_be_unique_and_well_formed(cls, value: list[str]) -> list[str]:
        if len(value) != len(set(value)):
            raise ValueError("A lista de fontes contém IDs repetidos")
        if any(not source_id.startswith("S") or not source_id[1:].isdigit() for source_id in value):
            raise ValueError("IDs de fontes devem seguir o formato S1, S2, ...")
        return value

    @model_validator(mode="after")
    def ids_must_be_positive(self) -> StructuredRAGOutput:
        if any(int(source_id[1:]) < 1 for source_id in self.source_ids):
            raise ValueError("IDs de fontes devem começar em S1")
        return self
