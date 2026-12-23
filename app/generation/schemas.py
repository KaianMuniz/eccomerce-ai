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
    """Structured answer status; reference membership is validated by the RAG pipeline."""

    model_config = ConfigDict(extra="forbid")

    answer: str = Field(
        min_length=1,
        description="Resposta concisa em português brasileiro, fundamentada no contexto.",
    )
    source_ids: list[str] = Field(
        description="IDs mínimos das fontes do contexto que sustentam os fatos informados.",
    )
    response_status: Literal["answered", "partial", "abstained"] = Field(
        description=(
            "answered: todos os detalhes solicitados estão sustentados; partial: há informação útil, "
            "mas pelo menos um detalhe material solicitado não consta; abstained: não há resposta parcial útil."
        ),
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
        if self.response_status in {"answered", "partial"} and not self.source_ids:
            raise ValueError("Respostas answered ou partial precisam citar ao menos uma fonte")
        if self.response_status == "abstained" and self.source_ids:
            raise ValueError("Abstenção sem informação útil não deve citar fontes")
        return self
