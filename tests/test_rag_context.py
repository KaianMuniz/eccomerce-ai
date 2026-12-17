from __future__ import annotations

from app.evaluation.schemas import RetrievedChunk
from app.rag.context import ContextBuilder


def hit(
    index: int,
    content: str,
    *,
    score: float = 1.0,
    metadata: dict | None = None,
) -> RetrievedChunk:
    return RetrievedChunk(
        chunk_index=index,
        score=score,
        section="Entregas",
        content=content,
        source="politicas.docx",
        document_type="docx",
        metadata=metadata or {},
    )


def test_context_preserves_rank_order_original_content_and_source_metadata() -> None:
    chunks = [
        hit(4, "  Prazo de envio é de cinco dias.  ", score=0.9, metadata={"_hybrid": {"ranks": {"bm25": 1}}}),
        hit(2, "Acompanhe o pedido na área do cliente.", score=0.8),
        hit(8, "Outro trecho de menor relevância.", score=0.7),
    ]
    context = ContextBuilder(max_chunks=2, max_chars=3000).build(chunks)

    assert [source.source_id for source in context.sources] == ["S1", "S2"]
    assert [source.chunk_index for source in context.sources] == [4, 2]
    assert context.sources[0].content == "  Prazo de envio é de cinco dias.  "
    assert context.sources[0].metadata == {"_hybrid": {"ranks": {"bm25": 1}}}
    assert '"source":"politicas.docx"' in context.text
    assert '"section":"Entregas"' in context.text
    assert context.character_count == len(context.text)


def test_context_deduplicates_repeated_chunk_identity_and_exact_content() -> None:
    context = ContextBuilder(max_chunks=5).build(
        [
            hit(0, "Regra repetida."),
            hit(0, "Versão duplicada do mesmo chunk."),
            hit(1, "Regra repetida."),
            hit(2, "Regra diferente."),
        ]
    )

    assert [source.chunk_index for source in context.sources] == [0, 2]
    assert [source.source_id for source in context.sources] == ["S1", "S2"]


def test_context_respects_character_budget_without_truncating_content() -> None:
    context = ContextBuilder(max_chunks=3, max_chars=260).build(
        [hit(0, "conteúdo longo " * 80), hit(1, "trecho curto")]
    )

    assert [source.chunk_index for source in context.sources] == [1]
    assert context.sources[0].content == "trecho curto"
    assert context.character_count <= 260


def test_context_with_no_chunks_is_empty() -> None:
    context = ContextBuilder().build([])

    assert context.sources == []
    assert context.text == "[]"
