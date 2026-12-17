from __future__ import annotations

import json

import pytest

from app.evaluation.schemas import RetrievedChunk
from app.rag.context import ContextBuilder
from app.rag.pipeline import RAGOutputError, RAGPipeline


class FakeRetriever:
    strategy_description = "Hybrid test"

    def __init__(self, hits: list[RetrievedChunk]) -> None:
        self.hits = hits
        self.calls: list[tuple[str, int]] = []

    def search(self, query: str, top_k: int = 5) -> list[RetrievedChunk]:
        self.calls.append((query, top_k))
        return self.hits[:top_k]


class FakeGenerator:
    model = "qwen-test"

    def __init__(self, output: str) -> None:
        self.output = output
        self.calls: list[tuple[str, str, dict | None]] = []

    def chat(self, system_prompt: str, user_prompt: str, *, format_schema=None) -> str:
        self.calls.append((system_prompt, user_prompt, format_schema))
        return self.output


def hit(index: int, content: str, score: float = 0.9) -> RetrievedChunk:
    return RetrievedChunk(
        chunk_index=index,
        score=score,
        section="Devoluções",
        content=content,
        source="Politicas.docx",
        document_type="docx",
        metadata={"_hybrid": {"ranks": {"bm25": index + 1, "vector": 1}}},
    )


def output(answer: str, source_ids: list[str], abstained: bool) -> str:
    return json.dumps(
        {"answer": answer, "source_ids": source_ids, "abstained": abstained},
        ensure_ascii=False,
    )


def test_pipeline_returns_answer_and_only_validated_references() -> None:
    retriever = FakeRetriever([hit(7, "Solicite a devolução pelo canal de atendimento.")])
    generator = FakeGenerator(output("Use o canal de atendimento para solicitar a devolução.", ["S1"], False))
    pipeline = RAGPipeline(retriever, generator, retrieval_top_k=8, context_builder=ContextBuilder(max_chunks=3))

    result = pipeline.answer(" Como faço uma devolução? ")

    assert retriever.calls == [("Como faço uma devolução?", 8)]
    assert result.answer == "Use o canal de atendimento para solicitar a devolução."
    assert result.abstained is False
    assert len(result.references) == 1
    assert result.references[0].source_id == "S1"
    assert result.references[0].source == "Politicas.docx"
    assert result.references[0].chunk_index == 7
    assert result.references[0].metadata == {"_hybrid": {"ranks": {"bm25": 8, "vector": 1}}}
    assert generator.calls[0][2]["type"] == "object"
    assert '"chunk_index":7' in generator.calls[0][1]


def test_pipeline_abstains_without_calling_generator_when_context_is_empty() -> None:
    generator = FakeGenerator(output("resposta", [], True))
    pipeline = RAGPipeline(FakeRetriever([]), generator)

    result = pipeline.answer("Qual é a regra?")

    assert result.abstained is True
    assert result.references == []
    assert "informações documentais suficientes" in result.answer
    assert generator.calls == []


@pytest.mark.parametrize(
    "generated",
    [
        output("Resposta sem uma fonte.", [], False),
        output("Resposta com fonte inventada.", ["S99"], False),
    ],
)
def test_pipeline_replaces_uncited_or_invented_source_answers_with_abstention(generated: str) -> None:
    pipeline = RAGPipeline(FakeRetriever([hit(1, "Conteúdo comprovável.")]), FakeGenerator(generated))

    result = pipeline.answer("Pergunta")

    assert result.abstained is True
    assert result.references == []
    assert "informações documentais suficientes" in result.answer


def test_pipeline_preserves_model_abstention_when_retrieved_context_is_insufficient() -> None:
    generator = FakeGenerator(output("O documento não informa o prazo.", [], True))
    pipeline = RAGPipeline(FakeRetriever([hit(1, "Texto que não responde sobre prazo.")]), generator)

    result = pipeline.answer("Qual prazo?")

    assert result.abstained is True
    assert result.answer == "O documento não informa o prazo."
    assert result.references == []


def test_pipeline_rejects_invalid_structured_output() -> None:
    pipeline = RAGPipeline(FakeRetriever([hit(1, "Evidência")]), FakeGenerator("não é JSON"))

    with pytest.raises(RAGOutputError, match="formato estruturado"):
        pipeline.answer("Pergunta")


def test_pipeline_closes_owned_services_once_in_reverse_order() -> None:
    closed: list[str] = []
    pipeline = RAGPipeline(
        FakeRetriever([]),
        FakeGenerator(output("não sei", [], True)),
        close_callbacks=(lambda: closed.append("embedder"), lambda: closed.append("generator")),
    )

    pipeline.close()
    pipeline.close()

    assert closed == ["generator", "embedder"]
