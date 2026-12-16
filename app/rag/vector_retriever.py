from __future__ import annotations

from app.embeddings.ollama import OllamaEmbeddingService
from app.evaluation.schemas import RetrievedChunk
from app.rag.exceptions import VectorIndexError
from app.rag.vector_store import ChromaVectorStore


class ChromaVectorRetriever:
    def __init__(self, store: ChromaVectorStore, embedding_service: OllamaEmbeddingService) -> None:
        if store.count == 0:
            raise VectorIndexError(
                "A collection vetorial está vazia. Crie o índice com: python -m app.ingestion.index_vectors"
            )
        self.store = store
        self.embedding_service = embedding_service
        self.strategy_description = (
            "Busca vetorial por distância cosseno em ChromaDB com embeddings locais do modelo "
            f"Ollama {embedding_service.model}."
        )

    def search(self, query: str, top_k: int = 5) -> list[RetrievedChunk]:
        if top_k < 1:
            raise ValueError("top_k precisa ser maior que zero")
        embedding = self.embedding_service.embed_query(query)
        self.store.ensure_dimension(len(embedding))
        result = self.store.query(embedding, top_k)
        ids = result.get("ids", [[]])[0] or []
        documents = result.get("documents", [[]])[0] or []
        metadatas = result.get("metadatas", [[]])[0] or []
        distances = result.get("distances", [[]])[0] or []
        hits: list[RetrievedChunk] = []
        for record_id, document, metadata, distance in zip(
            ids, documents, metadatas, distances, strict=True
        ):
            metadata = dict(metadata or {})
            try:
                chunk_index = int(metadata["chunk_index"])
            except (KeyError, TypeError, ValueError) as exc:
                raise VectorIndexError(
                    f"O registro vetorial {record_id!r} não tem chunk_index válido"
                ) from exc
            distance_value = float(distance)
            hits.append(
                RetrievedChunk(
                    chunk_index=chunk_index,
                    score=1.0 - distance_value,
                    distance=distance_value,
                    chunk_id=record_id,
                    source=str(metadata.get("source", "")) or None,
                    section=str(metadata.get("section", "")) or None,
                    document_type=str(metadata.get("document_type", "")) or None,
                    metadata=metadata,
                    content=document or "",
                )
            )
        return hits
