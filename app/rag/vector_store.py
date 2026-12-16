from __future__ import annotations

from pathlib import Path
from typing import Sequence

import chromadb
from chromadb.config import Settings as ChromaSettings

from app.core.config import settings
from app.rag.exceptions import (
    VectorIndexConfigurationError,
    VectorIndexConsistencyError,
    VectorIndexError,
    VectorIndexNotFoundError,
)
from app.rag.schemas import StoredVectorRecord, VectorRecord

_DISTANCE_SPACE = "cosine"


class ChromaVectorStore:
    """Acesso ao Chroma persistente, separado do SQLite de conversas."""

    def __init__(
        self,
        *,
        persist_directory: str | Path | None = None,
        collection_name: str | None = None,
        embedding_model: str | None = None,
        create: bool = True,
        allow_rebuild: bool = False,
    ) -> None:
        self.persist_directory = Path(persist_directory or settings.chroma_persist_directory).expanduser()
        self.persist_directory.mkdir(parents=True, exist_ok=True)
        self.collection_name = collection_name or settings.chroma_collection_name
        self.embedding_model = embedding_model or settings.embedding_model
        try:
            self.client = chromadb.PersistentClient(
                path=str(self.persist_directory),
                settings=ChromaSettings(anonymized_telemetry=False),
            )
            if create:
                self.collection = self.client.get_or_create_collection(
                    name=self.collection_name,
                    metadata={
                        "hnsw:space": _DISTANCE_SPACE,
                        "vector_distance_metric": _DISTANCE_SPACE,
                        "embedding_model": self.embedding_model,
                    },
                )
            else:
                self.collection = self.client.get_collection(name=self.collection_name)
        except chromadb.errors.NotFoundError as exc:
            raise VectorIndexNotFoundError(
                f"Collection {self.collection_name!r} não existe em {self.persist_directory}"
            ) from exc
        except Exception as exc:
            raise VectorIndexError(f"Não foi possível abrir o ChromaDB: {exc}") from exc
        self._validate_collection_configuration(allow_rebuild=allow_rebuild)

    def _validate_collection_configuration(self, *, allow_rebuild: bool) -> None:
        metadata = dict(self.collection.metadata or {})
        model_matches = metadata.get("embedding_model") == self.embedding_model
        configured_space = metadata.get("vector_distance_metric", metadata.get("hnsw:space", "l2"))
        space_matches = configured_space == _DISTANCE_SPACE
        if model_matches and space_matches:
            return
        if allow_rebuild:
            return
        raise VectorIndexConfigurationError(
            f"Collection {self.collection_name!r} usa model={metadata.get('embedding_model')!r} "
            f"e distância={configured_space!r}; configuração atual exige "
            f"model={self.embedding_model!r} e distância={_DISTANCE_SPACE!r}. "
            "Reconstrua com --rebuild para evitar misturar vetores incompatíveis."
        )

    @property
    def count(self) -> int:
        try:
            return self.collection.count()
        except Exception as exc:
            raise VectorIndexError(f"Não foi possível contar registros no ChromaDB: {exc}") from exc

    @property
    def embedding_dimension(self) -> int | None:
        dimension = (self.collection.metadata or {}).get("embedding_dimension")
        return int(dimension) if dimension is not None else None

    def ensure_dimension(self, dimension: int) -> None:
        existing = self.embedding_dimension
        if existing is not None and existing != dimension:
            raise VectorIndexConfigurationError(
                f"A collection usa vetores de {existing} dimensões, mas o modelo retornou {dimension}; "
                "reconstrua o índice com --rebuild."
            )

    def set_dimension(self, dimension: int) -> None:
        self.ensure_dimension(dimension)
        metadata = dict(self.collection.metadata or {})
        metadata["embedding_model"] = self.embedding_model
        metadata["embedding_dimension"] = dimension
        metadata["vector_distance_metric"] = _DISTANCE_SPACE
        # ChromaDB treats hnsw:space as immutable collection configuration and
        # rejects it in modify(), even when its value is unchanged.
        metadata.pop("hnsw:space", None)
        try:
            self.collection.modify(metadata=metadata)
        except Exception as exc:
            raise VectorIndexError(f"Não foi possível salvar a dimensão do embedding: {exc}") from exc

    def records_for_source(self, source: str) -> dict[str, StoredVectorRecord]:
        try:
            result = self.collection.get(
                where={"source": source},
                include=["documents", "metadatas", "embeddings"],
            )
        except Exception as exc:
            raise VectorIndexError(f"Não foi possível ler registros do ChromaDB: {exc}") from exc
        records: dict[str, StoredVectorRecord] = {}
        documents = result.get("documents") or []
        metadatas = result.get("metadatas") or []
        embeddings = result.get("embeddings")
        if embeddings is None:
            embeddings = []
        for index, record_id in enumerate(result.get("ids") or []):
            vector = embeddings[index]
            if hasattr(vector, "tolist"):
                vector = vector.tolist()
            records[record_id] = StoredVectorRecord(
                id=record_id,
                document=documents[index] or "",
                embedding=[float(value) for value in vector],
                metadata=dict(metadatas[index] or {}),
            )
        return records

    def all_records(self) -> dict[str, StoredVectorRecord]:
        try:
            result = self.collection.get(include=["documents", "metadatas", "embeddings"])
        except Exception as exc:
            raise VectorIndexError(f"Não foi possível capturar o índice atual: {exc}") from exc
        return self._records_from_result(result)

    @staticmethod
    def _records_from_result(result: dict) -> dict[str, StoredVectorRecord]:
        records: dict[str, StoredVectorRecord] = {}
        documents = result.get("documents") or []
        metadatas = result.get("metadatas") or []
        embeddings = result.get("embeddings")
        if embeddings is None:
            embeddings = []
        for index, record_id in enumerate(result.get("ids") or []):
            vector = embeddings[index]
            if hasattr(vector, "tolist"):
                vector = vector.tolist()
            records[record_id] = StoredVectorRecord(
                id=record_id,
                document=documents[index] or "",
                embedding=[float(value) for value in vector],
                metadata=dict(metadatas[index] or {}),
            )
        return records

    def upsert(self, records: Sequence[VectorRecord | StoredVectorRecord]) -> None:
        if not records:
            return
        try:
            self.collection.upsert(
                ids=[record.id for record in records],
                embeddings=[record.embedding for record in records],
                documents=[record.document for record in records],
                metadatas=[record.metadata for record in records],
            )
        except Exception as exc:
            raise VectorIndexError(f"Falha ao gravar chunks no ChromaDB: {exc}") from exc

    def delete(self, ids: Sequence[str]) -> None:
        if not ids:
            return
        try:
            self.collection.delete(ids=list(ids))
        except Exception as exc:
            raise VectorIndexError(f"Falha ao remover chunks antigos do ChromaDB: {exc}") from exc

    def query(self, embedding: Sequence[float], top_k: int) -> dict:
        if top_k < 1:
            raise ValueError("top_k precisa ser maior que zero")
        if self.count == 0:
            return {"ids": [[]], "documents": [[]], "metadatas": [[]], "distances": [[]]}
        try:
            return self.collection.query(
                query_embeddings=[list(embedding)],
                n_results=min(top_k, self.count),
                include=["documents", "metadatas", "distances"],
            )
        except Exception as exc:
            raise VectorIndexError(f"Falha na busca vetorial do ChromaDB: {exc}") from exc

    def apply_source_changes(
        self,
        *,
        source: str,
        upserts: Sequence[VectorRecord],
        delete_ids: Sequence[str],
        dimension: int,
    ) -> None:
        self.ensure_dimension(dimension)
        previous = self.records_for_source(source)
        try:
            self.upsert(upserts)
            self.delete(delete_ids)
            self.set_dimension(dimension)
        except Exception as write_error:
            try:
                self._restore_source(source, previous)
            except Exception as restore_error:
                raise VectorIndexConsistencyError(
                    "A atualização do índice falhou e a restauração do estado anterior também falhou. "
                    f"Falha de gravação: {write_error}; falha de restauração: {restore_error}"
                ) from restore_error
            raise VectorIndexError(
                f"A atualização falhou; os registros anteriores da fonte foram restaurados: {write_error}"
            ) from write_error

    def _restore_source(self, source: str, previous: dict[str, StoredVectorRecord]) -> None:
        current = self.records_for_source(source)
        self.delete(list(current))
        self.upsert(list(previous.values()))

    def rebuild(self, records: Sequence[VectorRecord], dimension: int) -> None:
        previous = self.all_records()
        previous_metadata = dict(self.collection.metadata or {})
        try:
            self.client.delete_collection(name=self.collection_name)
            self.collection = self.client.create_collection(
                name=self.collection_name,
                metadata={
                    "hnsw:space": _DISTANCE_SPACE,
                    "vector_distance_metric": _DISTANCE_SPACE,
                    "embedding_model": self.embedding_model,
                    "embedding_dimension": dimension,
                },
            )
            self.upsert(records)
        except Exception as rebuild_error:
            try:
                try:
                    self.client.delete_collection(name=self.collection_name)
                except chromadb.errors.NotFoundError:
                    pass
                restore_metadata = dict(previous_metadata)
                restore_space = restore_metadata.pop(
                    "vector_distance_metric",
                    restore_metadata.get("hnsw:space", "l2"),
                )
                restore_metadata["hnsw:space"] = restore_space
                self.collection = self.client.create_collection(
                    name=self.collection_name,
                    metadata=restore_metadata or {
                        "hnsw:space": _DISTANCE_SPACE,
                        "vector_distance_metric": _DISTANCE_SPACE,
                        "embedding_model": self.embedding_model,
                    },
                )
                self.upsert(list(previous.values()))
            except Exception as restore_error:
                raise VectorIndexConsistencyError(
                    "A reconstrução falhou e não foi possível restaurar a collection anterior. "
                    f"Falha de reconstrução: {rebuild_error}; falha de restauração: {restore_error}"
                ) from restore_error
            raise VectorIndexError(
                f"A reconstrução falhou; a collection anterior foi restaurada: {rebuild_error}"
            ) from rebuild_error
