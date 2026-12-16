from __future__ import annotations

import hashlib
import math

from app.core.config import settings
from app.embeddings.ollama import OllamaEmbeddingService
from app.evaluation.schemas import ChunkCollection, ChunkRecord
from app.rag.schemas import IndexingSummary, VectorRecord
from app.rag.vector_store import ChromaVectorStore


def stable_chunk_id(source: str, chunk_index: int) -> str:
    identity = f"{source}\0{chunk_index}".encode("utf-8")
    return hashlib.sha256(identity).hexdigest()


class VectorIndexService:
    def __init__(
        self,
        store: ChromaVectorStore,
        embedding_service: OllamaEmbeddingService,
        *,
        batch_size: int | None = None,
    ) -> None:
        self.store = store
        self.embedding_service = embedding_service
        if self.embedding_service.model != self.store.embedding_model:
            raise ValueError(
                "O modelo do serviço de embeddings diverge do modelo configurado na collection"
            )
        self.batch_size = settings.embedding_batch_size if batch_size is None else batch_size
        if self.batch_size < 1:
            raise ValueError("batch_size precisa ser maior que zero")

    def index(self, chunk_file: ChunkCollection, *, rebuild: bool = False) -> IndexingSummary:
        source = chunk_file.source
        chunks = chunk_file.chunks
        previous_total = self.store.count if rebuild else 0
        if any(chunk.source != source for chunk in chunks):
            raise ValueError("Todos os chunks devem pertencer à origem declarada no arquivo")

        current = {} if rebuild else self.store.records_for_source(source)
        desired = {stable_chunk_id(source, chunk.chunk_index): chunk for chunk in chunks}
        if len(desired) != len(chunks):
            raise ValueError("Há IDs de chunks duplicados na entrada")

        changed: list[tuple[str, ChunkRecord, dict[str, str | int | float | bool]]] = []
        ignored_count = 0
        for chunk_id, chunk in desired.items():
            metadata = self._metadata(chunk)
            old = current.get(chunk_id)
            if (
                not rebuild
                and old is not None
                and old.metadata.get("content_sha256") == metadata["content_sha256"]
                and old.metadata.get("embedding_model") == self.embedding_service.model
            ):
                ignored_count += 1
                continue
            changed.append((chunk_id, chunk, metadata))

        vectors: list[list[float]] = []
        for start in range(0, len(changed), self.batch_size):
            batch = changed[start : start + self.batch_size]
            vectors.extend(self.embedding_service.embed_documents([item[1].content for item in batch]))
        if len(vectors) != len(changed):
            raise ValueError(
                f"O serviço retornou {len(vectors)} embeddings para {len(changed)} chunks alterados"
            )
        dimensions = {len(vector) for vector in vectors}
        if not vectors:
            dimension = self.store.embedding_dimension
            if dimension is None:
                raise ValueError("Não há dimensão conhecida para um índice sem vetores")
        elif 0 in dimensions or len(dimensions) != 1:
            raise ValueError("Os embeddings retornados têm dimensões vazias ou inconsistentes")
        else:
            dimension = len(vectors[0])
        if any(not all(math.isfinite(value) for value in vector) for vector in vectors):
            raise ValueError("Os embeddings contêm valores não finitos")

        if not rebuild:
            self.store.ensure_dimension(dimension)
        records = [
            VectorRecord(
                id=chunk_id,
                document=chunk.content,
                embedding=vector,
                metadata=metadata,
            )
            for (chunk_id, chunk, metadata), vector in zip(changed, vectors, strict=True)
        ]

        removed_ids = list(set(current) - set(desired)) if not rebuild else []
        if rebuild:
            self.store.rebuild(records, dimension)
            previous_total = len(current)
            added_count = len(chunks)
            updated_count = 0
            ignored_count = 0
            removed_count = max(0, previous_total - len(desired))
        else:
            added_count = sum(chunk_id not in current for chunk_id, _, _ in changed)
            updated_count = len(changed) - added_count
            self.store.apply_source_changes(
                source=source,
                upserts=records,
                delete_ids=removed_ids,
                dimension=dimension,
            )
            removed_count = len(removed_ids)

        return IndexingSummary(
            source=source,
            processed_count=len(chunks),
            added_count=added_count,
            updated_count=updated_count,
            ignored_count=ignored_count,
            removed_count=removed_count,
            total_count=self.store.count,
            embedding_model=self.embedding_service.model,
            embedding_dimension=dimension,
        )

    def _metadata(self, chunk: ChunkRecord) -> dict[str, str | int | float | bool]:
        content_hash = hashlib.sha256(chunk.content.encode("utf-8")).hexdigest()
        metadata: dict[str, str | int | float | bool] = {
            "source": chunk.source,
            "chunk_index": chunk.chunk_index,
            "document_type": chunk.document_type,
            "content_sha256": content_hash,
            "embedding_model": self.embedding_service.model,
        }
        if chunk.section is not None:
            metadata["section"] = chunk.section
        return metadata

