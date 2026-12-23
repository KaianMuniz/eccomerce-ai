from __future__ import annotations

import json

import pytest

from app.evaluation.schemas import RetrievedChunk
from app.evaluation.loader import load_dataset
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


def output(answer: str, source_ids: list[str], status: str) -> str:
    return json.dumps(
        {"answer": answer, "source_ids": source_ids, "response_status": status},
        ensure_ascii=False,
    )


def test_pipeline_returns_answer_and_only_validated_references() -> None:
    retriever = FakeRetriever([hit(7, "Solicite a devolução pelo canal de atendimento.")])
    generator = FakeGenerator(output("Use o canal de atendimento para solicitar a devolução.", ["S1"], "answered"))
    pipeline = RAGPipeline(retriever, generator, retrieval_top_k=8, context_builder=ContextBuilder(max_chunks=3))

    result = pipeline.answer(" Como faço uma devolução? ")

    assert retriever.calls == [("Como faço uma devolução?", 8)]
    assert result.answer == "Use o canal de atendimento para solicitar a devolução."
    assert result.abstained is False
    assert result.response_status == "answered"
    assert len(result.references) == 1
    assert result.references[0].source_id == "S1"
    assert result.references[0].source == "Politicas.docx"
    assert result.references[0].chunk_index == 7
    assert result.references[0].metadata == {"_hybrid": {"ranks": {"bm25": 8, "vector": 1}}}
    assert result.context_sources[0].source_id == "S1"
    assert result.context_sources[0].content == "Solicite a devolução pelo canal de atendimento."
    assert result.citation_validation_passed is True
    assert "context_sources" not in result.model_dump()
    assert generator.calls[0][2]["type"] == "object"
    assert '"chunk_index":7' in generator.calls[0][1]


def test_fully_grounded_answer_is_not_abstention_even_when_it_says_what_is_not_stored() -> None:
    generator = FakeGenerator(
        output(
            "A loja nÃ£o armazena os dados completos do cartÃ£o; o prestador processa esses dados.",
            ["S1"],
            "answered",
        )
    )
    pipeline = RAGPipeline(
        FakeRetriever([hit(20, "Dados completos do cartÃ£o sÃ£o processados pelo prestador e nÃ£o ficam armazenados pela loja.")]),
        generator,
    )

    result = pipeline.answer("Quais dados completos do cartÃ£o ficam armazenados pela loja?")

    assert "nÃ£o armazena" in result.answer
    assert result.response_status == "answered"
    assert result.abstained is False
    assert [reference.chunk_index for reference in result.references] == [20]


def test_pipeline_abstains_without_calling_generator_when_context_is_empty() -> None:
    generator = FakeGenerator(output("resposta", [], "abstained"))
    pipeline = RAGPipeline(FakeRetriever([]), generator)

    result = pipeline.answer("Qual é a regra?")

    assert result.abstained is True
    assert result.response_status == "abstained"
    assert result.references == []
    assert "informações documentais suficientes" in result.answer
    assert generator.calls == []


@pytest.mark.parametrize(
    "generated",
    [
        output("Resposta com fonte inventada.", ["S99"], "answered"),
    ],
)
def test_pipeline_replaces_invented_source_answers_with_abstention(generated: str) -> None:
    pipeline = RAGPipeline(FakeRetriever([hit(1, "Conteúdo comprovável.")]), FakeGenerator(generated))

    result = pipeline.answer("Pergunta")

    assert result.abstained is True
    assert result.references == []
    assert result.citation_validation_passed is False
    assert len(result.context_sources) == 1
    assert "informações documentais suficientes" in result.answer


def test_pipeline_preserves_explicit_abstention_when_retrieved_context_is_insufficient() -> None:
    generator = FakeGenerator(output("O documento não informa o prazo.", [], "abstained"))
    pipeline = RAGPipeline(FakeRetriever([hit(1, "Texto que não responde sobre prazo.")]), generator)

    result = pipeline.answer("Qual prazo?")

    assert result.abstained is True
    assert result.response_status == "abstained"
    assert result.answer == "O documento não informa o prazo."
    assert result.references == []


def test_pipeline_preserves_useful_partial_answer_and_marks_full_question_abstained() -> None:
    generator = FakeGenerator(
        output(
            "A política informa que o prazo depende do fabricante, mas não contém o prazo exato deste modelo.",
            ["S1"],
            "partial",
        )
    )
    pipeline = RAGPipeline(FakeRetriever([hit(18, "A garantia contratual deve ser consultada na página do produto.")]), generator)

    result = pipeline.answer("Qual é o prazo exato da garantia deste modelo?")

    assert "não contém o prazo exato" in result.answer
    assert result.response_status == "partial"
    assert result.abstained is True
    assert [reference.source_id for reference in result.references] == ["S1"]
    assert result.citation_validation_passed is True


def test_pipeline_can_receive_duplicate_summary_but_keep_only_specific_cited_section() -> None:
    detailed = RetrievedChunk(
        chunk_index=17,
        score=0.0325,
        section="13. REEMBOLSOS E ESTORNOS",
        content="A loja processa o reembolso em até 5 dias úteis após confirmar a elegibilidade.",
        source="Politicas.docx",
        document_type="docx",
        metadata={},
    )
    summary = RetrievedChunk(
        chunk_index=33,
        score=0.0313,
        section="ANEXO — RESUMO DAS CONDIÇÕES COMERCIAIS",
        content="Reembolso operacional: processamento em até 5 dias úteis após validação.",
        source="Politicas.docx",
        document_type="docx",
        metadata={},
    )
    generator = FakeGenerator(
        output(
            "A política prevê até cinco dias úteis após a validação da elegibilidade.",
            ["S1"],
            "answered",
        )
    )
    pipeline = RAGPipeline(FakeRetriever([detailed, summary]), generator)

    result = pipeline.answer("Qual prazo operacional demonstrativo a política prevê para processar um reembolso?")

    system_prompt = generator.calls[0][0]
    user_prompt = generator.calls[0][1]
    assert "menor conjunto de fontes" in system_prompt
    assert "seção detalhada" in system_prompt
    assert "chunk_index\":33" in user_prompt
    assert [reference.chunk_index for reference in result.references] == [17]
    assert result.citation_validation_passed is True


@pytest.mark.parametrize(
    ("question_id", "expected_status", "answer_fragment"),
    [
        (
            "warranty-noanswer-01",
            "partial",
            "não informa o prazo exato",
        ),
        (
            "tracking-noanswer-01",
            "partial",
            "não informa a URL nem o código",
        ),
        (
            "payment-provider-noanswer-01",
            "partial",
            "não identifica o nome do prestador",
        ),
        (
            "shipping-noanswer-01",
            "partial",
            "não informa o valor exato",
        ),
    ],
)
def test_unanswerable_dataset_questions_keep_partial_information_and_abstain(
    question_id: str,
    expected_status: str,
    answer_fragment: str,
) -> None:
    question = next(item for item in load_dataset().questions if item.id == question_id)
    assert question.answerable is False
    answer_text = (
        f"A política tem informação relacionada, mas {answer_fragment} solicitado."
    )
    pipeline = RAGPipeline(
        FakeRetriever([hit(0, "Trecho geral que contém informação relacionada.")]),
        FakeGenerator(output(answer_text, ["S1"], expected_status)),
    )

    result = pipeline.answer(question.question)

    assert answer_fragment in result.answer
    assert result.response_status == expected_status
    assert result.abstained is True
    assert [source.source_id for source in result.references] == ["S1"]


def test_pipeline_rejects_status_that_claims_complete_answer_without_sources() -> None:
    pipeline = RAGPipeline(
        FakeRetriever([hit(0, "Trecho que não prova a resposta.")]),
        FakeGenerator(output("Resposta", [], "answered")),
    )

    with pytest.raises(RAGOutputError, match="formato estruturado"):
        pipeline.answer("Pergunta")


def test_pipeline_rejects_invalid_structured_output() -> None:
    pipeline = RAGPipeline(FakeRetriever([hit(1, "Evidência")]), FakeGenerator("não é JSON"))

    with pytest.raises(RAGOutputError, match="formato estruturado"):
        pipeline.answer("Pergunta")


def test_pipeline_closes_owned_services_once_in_reverse_order() -> None:
    closed: list[str] = []
    pipeline = RAGPipeline(
        FakeRetriever([]),
        FakeGenerator(output("não sei", [], "abstained")),
        close_callbacks=(lambda: closed.append("embedder"), lambda: closed.append("generator")),
    )

    pipeline.close()
    pipeline.close()

    assert closed == ["generator", "embedder"]
