from __future__ import annotations

import pytest

from app.evaluation.hybrid import HybridRetrievalError, HybridRetriever
from app.evaluation.schemas import RetrievedChunk


class RankedRetriever:
    strategy_description = "fake"

    def __init__(self, hits: list[RetrievedChunk] | None = None, error: Exception | None = None) -> None:
        self.hits = hits or []
        self.error = error
        self.calls: list[tuple[str, int]] = []

    def search(self, query: str, top_k: int = 5) -> list[RetrievedChunk]:
        self.calls.append((query, top_k))
        if self.error:
            raise self.error
        return self.hits[:top_k]


def hit(
    chunk_index: int,
    *,
    score: float,
    source: str = "policy.docx",
    content: str | None = None,
    metadata: dict | None = None,
    chunk_id: str | None = None,
    distance: float | None = None,
) -> RetrievedChunk:
    return RetrievedChunk(
        chunk_index=chunk_index,
        score=score,
        section="Pagamentos",
        content=content or f"conteúdo {chunk_index}",
        source=source,
        document_type="docx",
        metadata=metadata or {},
        chunk_id=chunk_id,
        distance=distance,
    )


def test_rrf_combines_rank_positions_without_adding_original_scores() -> None:
    bm25 = RankedRetriever(
        [
            hit(0, score=100.0),
            hit(1, score=80.0, content="conteúdo BM25", metadata={"bm25_field": "preservar"}),
        ]
    )
    vector = RankedRetriever(
        [
            hit(
                1,
                score=0.97,
                content="conteúdo vetorial",
                metadata={"vector_field": "preservar"},
                chunk_id="stable-vector-id",
                distance=0.03,
            ),
            hit(2, score=0.86),
        ]
    )

    results = HybridRetriever(bm25, vector, rrf_k=60, bm25_candidate_k=10, vector_candidate_k=8).search(
        "pagamento", top_k=3
    )

    assert [item.chunk_index for item in results] == [1, 0, 2]
    fused = results[0]
    assert fused.score == pytest.approx(1 / 62 + 1 / 61)
    assert fused.score != pytest.approx(80.0 + 0.97)
    assert fused.content == "conteúdo BM25"
    assert fused.chunk_id == "stable-vector-id"
    assert fused.distance == pytest.approx(0.03)
    assert fused.metadata["bm25_field"] == "preservar"
    assert fused.metadata["vector_field"] == "preservar"
    assert fused.metadata["_hybrid"] == {
        "rrf_k": 60,
        "ranks": {"bm25": 2, "vector": 1},
        "component_scores": {"bm25": 80.0, "vector": 0.97},
    }


def test_hybrid_requests_independent_candidate_counts_and_limits_final_results() -> None:
    bm25 = RankedRetriever([hit(index, score=10 - index) for index in range(4)])
    vector = RankedRetriever([hit(index + 4, score=1 - index / 10) for index in range(4)])
    retriever = HybridRetriever(
        bm25,
        vector,
        rrf_k=25,
        bm25_candidate_k=2,
        vector_candidate_k=3,
    )

    results = retriever.search("query", top_k=2)

    assert bm25.calls == [("query", 2)]
    assert vector.calls == [("query", 3)]
    assert len(results) == 2
    assert "k=25" in retriever.strategy_description


@pytest.mark.parametrize(
    ("bm25_error", "vector_error", "message"),
    [
        (RuntimeError("offline lexical"), None, "BM25 falhou"),
        (None, RuntimeError("offline dense"), "vetorial falhou"),
    ],
)
def test_hybrid_reports_failure_of_either_required_mechanism(
    bm25_error: Exception | None,
    vector_error: Exception | None,
    message: str,
) -> None:
    retriever = HybridRetriever(
        RankedRetriever([hit(0, score=1)], error=bm25_error),
        RankedRetriever([hit(0, score=1)], error=vector_error),
    )

    with pytest.raises(HybridRetrievalError, match=message):
        retriever.search("query")


@pytest.mark.parametrize(
    ("rrf_k", "bm25_candidate_k", "vector_candidate_k"),
    [(0, 10, 10), (60, 0, 10), (60, 10, 0)],
)
def test_hybrid_rejects_invalid_parameters(
    rrf_k: int,
    bm25_candidate_k: int,
    vector_candidate_k: int,
) -> None:
    with pytest.raises(ValueError):
        HybridRetriever(
            RankedRetriever(),
            RankedRetriever(),
            rrf_k=rrf_k,
            bm25_candidate_k=bm25_candidate_k,
            vector_candidate_k=vector_candidate_k,
        )
