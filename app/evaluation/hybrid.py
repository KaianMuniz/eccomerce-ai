from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from app.evaluation.retrieval import Retriever
from app.evaluation.schemas import RetrievedChunk


class HybridRetrievalError(RuntimeError):
    """Um dos mecanismos necessários à busca híbrida falhou."""


@dataclass
class _FusedItem:
    chunk: RetrievedChunk
    ranks: dict[str, int] = field(default_factory=dict)
    component_scores: dict[str, float] = field(default_factory=dict)


class HybridRetriever:
    """Combina rankings BM25 e vetorial com Reciprocal Rank Fusion."""

    def __init__(
        self,
        bm25_retriever: Retriever,
        vector_retriever: Retriever,
        *,
        rrf_k: int = 60,
        bm25_candidate_k: int = 10,
        vector_candidate_k: int = 10,
    ) -> None:
        if rrf_k < 1:
            raise ValueError("rrf_k precisa ser pelo menos 1")
        if bm25_candidate_k < 1 or vector_candidate_k < 1:
            raise ValueError("As quantidades de candidatos precisam ser maiores que zero")
        self.bm25_retriever = bm25_retriever
        self.vector_retriever = vector_retriever
        self.rrf_k = rrf_k
        self.bm25_candidate_k = bm25_candidate_k
        self.vector_candidate_k = vector_candidate_k
        self.strategy_description = (
            "Reciprocal Rank Fusion (RRF) de BM25 lexical e busca vetorial ChromaDB/Ollama; "
            f"k={rrf_k}, candidatos BM25={bm25_candidate_k}, "
            f"candidatos vetoriais={vector_candidate_k}. As pontuações originais não são somadas."
        )

    @staticmethod
    def _identity(chunk: RetrievedChunk) -> tuple[str, int]:
        # BM25 e Chroma indexam a mesma origem e índice. chunk_id só existe no
        # resultado vetorial e, por isso, não pode ser a chave comum da fusão.
        return (chunk.source or "", chunk.chunk_index)

    @staticmethod
    def _merge_chunk(existing: RetrievedChunk, candidate: RetrievedChunk) -> RetrievedChunk:
        metadata = dict(existing.metadata)
        metadata.update(candidate.metadata)
        return RetrievedChunk(
            chunk_index=existing.chunk_index,
            score=existing.score,
            section=existing.section or candidate.section,
            content=existing.content or candidate.content,
            chunk_id=existing.chunk_id or candidate.chunk_id,
            source=existing.source or candidate.source,
            document_type=existing.document_type or candidate.document_type,
            metadata=metadata,
            distance=existing.distance if existing.distance is not None else candidate.distance,
        )

    def search(self, query: str, top_k: int = 5) -> list[RetrievedChunk]:
        if top_k < 1:
            raise ValueError("top_k precisa ser maior que zero")

        try:
            bm25_hits = self.bm25_retriever.search(query, top_k=self.bm25_candidate_k)
        except Exception as exc:
            raise HybridRetrievalError(f"O retriever BM25 falhou: {exc}") from exc
        try:
            vector_hits = self.vector_retriever.search(query, top_k=self.vector_candidate_k)
        except Exception as exc:
            raise HybridRetrievalError(f"O retriever vetorial falhou: {exc}") from exc

        fused: dict[tuple[str, int], _FusedItem] = {}
        for name, hits in (("bm25", bm25_hits), ("vector", vector_hits)):
            for rank, hit in enumerate(hits, start=1):
                identity = self._identity(hit)
                item = fused.get(identity)
                if item is None:
                    item = _FusedItem(chunk=hit)
                    fused[identity] = item
                else:
                    item.chunk = self._merge_chunk(item.chunk, hit)
                # Repetições dentro de um mesmo mecanismo contam uma única vez
                # e usam a primeira posição daquele ranking.
                item.ranks.setdefault(name, rank)
                item.component_scores.setdefault(name, hit.score)

        ranked: list[tuple[float, int, str, _FusedItem]] = []
        for (source, chunk_index), item in fused.items():
            rrf_score = sum(1.0 / (self.rrf_k + rank) for rank in item.ranks.values())
            best_rank = min(item.ranks.values())
            ranked.append((rrf_score, best_rank, source, item))
        ranked.sort(key=lambda entry: (-entry[0], entry[1], entry[3].chunk.chunk_index, entry[2]))

        results: list[RetrievedChunk] = []
        for rrf_score, _best_rank, _source, item in ranked[:top_k]:
            metadata: dict[str, Any] = dict(item.chunk.metadata)
            metadata["_hybrid"] = {
                "rrf_k": self.rrf_k,
                "ranks": dict(item.ranks),
                "component_scores": dict(item.component_scores),
            }
            results.append(item.chunk.model_copy(update={"score": rrf_score, "metadata": metadata}))
        return results
