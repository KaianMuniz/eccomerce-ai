from __future__ import annotations

from pathlib import Path

import httpx
import pytest

from app.embeddings.exceptions import (
    EmbeddingConnectionError,
    EmbeddingModelNotFoundError,
    EmbeddingResponseError,
)
from app.embeddings.ollama import OllamaEmbeddingService
from app.core.config import Settings
from app.evaluation.evaluate import evaluate_dataset
from app.evaluation.comparison import render_comparison
from app.evaluation.hybrid import HybridRetriever
from app.evaluation.retrieval import BM25LexicalRetriever
from app.evaluation.schemas import ChunkRecord, DatasetQuestion, DatasetChunking, QADataset
from app.rag.exceptions import VectorIndexError
from app.rag.indexing import VectorIndexService, stable_chunk_id
from app.rag.schemas import VectorRecord
from app.rag.vector_retriever import ChromaVectorRetriever
from app.rag.vector_store import ChromaVectorStore


class FakeEmbeddingService:
    model = "test-embedding-model"

    def __init__(self) -> None:
        self.document_calls: list[list[str]] = []
        self.fail = False

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        if self.fail:
            raise EmbeddingConnectionError("offline fake")
        self.document_calls.append(list(texts))
        return [self._vector(text) for text in texts]

    def embed_query(self, text: str) -> list[float]:
        return self._vector(text)

    @staticmethod
    def _vector(text: str) -> list[float]:
        text = text.casefold()
        if "beta" in text:
            return [0.0, 1.0, 0.0]
        if "gamma" in text:
            return [0.0, 0.0, 1.0]
        if "delta" in text:
            return [0.7, 0.7, 0.0]
        return [1.0, 0.0, 0.0]


def make_chunk_file(*texts: str, source: str = "policy.docx"):
    chunks = [
        ChunkRecord(
            source=source,
            section="Teste",
            chunk_index=index,
            content=text,
            document_type="docx",
        )
        for index, text in enumerate(texts)
    ]
    from app.evaluation.schemas import ChunkCollection

    return ChunkCollection(
        source=source,
        document_type="docx",
        chunk_count=len(chunks),
        chunk_size_chars=1200,
        overlap_chars=180,
        chunks=chunks,
    )


def make_store(path: Path) -> ChromaVectorStore:
    return ChromaVectorStore(
        persist_directory=path,
        collection_name="test_policy_chunks",
        embedding_model=FakeEmbeddingService.model,
    )


def test_ollama_and_chroma_settings_load_from_environment(monkeypatch) -> None:
    monkeypatch.setenv("OLLAMA_BASE_URL", "http://127.0.0.1:11434")
    monkeypatch.setenv("EMBEDDING_MODEL", "test-embedding-model")
    monkeypatch.setenv("CHROMA_PERSIST_DIRECTORY", "./local-vector-data")
    monkeypatch.setenv("CHROMA_COLLECTION_NAME", "policy-test")
    monkeypatch.setenv("OLLAMA_TIMEOUT_SECONDS", "75")
    monkeypatch.setenv("EMBEDDING_BATCH_SIZE", "8")
    monkeypatch.setenv("HYBRID_RRF_K", "42")
    monkeypatch.setenv("HYBRID_BM25_CANDIDATE_K", "12")
    monkeypatch.setenv("HYBRID_VECTOR_CANDIDATE_K", "14")

    loaded = Settings(_env_file=None)

    assert loaded.ollama_base_url == "http://127.0.0.1:11434"
    assert loaded.embedding_model == "test-embedding-model"
    assert loaded.chroma_persist_directory == Path("local-vector-data")
    assert loaded.chroma_collection_name == "policy-test"
    assert loaded.ollama_timeout_seconds == 75
    assert loaded.embedding_batch_size == 8
    assert loaded.hybrid_rrf_k == 42
    assert loaded.hybrid_bm25_candidate_k == 12
    assert loaded.hybrid_vector_candidate_k == 14


def test_ollama_embedding_service_batches_and_validates_dimensions() -> None:
    requests: list[dict] = []

    def handler(request: httpx.Request) -> httpx.Response:
        import json

        payload = json.loads(request.content)
        requests.append(payload)
        return httpx.Response(
            200,
            json={
                "model": payload["model"],
                "embeddings": [[0.1 + index, 0.2 + index] for index, _ in enumerate(payload["input"])],
            },
        )

    client = httpx.Client(transport=httpx.MockTransport(handler))
    service = OllamaEmbeddingService(
        base_url="http://ollama.test:11434/",
        model="test-model",
        client=client,
    )
    try:
        vectors = service.embed_documents(["primeiro", "segundo"])
        assert vectors == [[0.1, 0.2], [1.1, 1.2]]
        assert requests[0]["input"] == ["primeiro", "segundo"]
        assert requests[0]["truncate"] is False
        assert service.embed_query("consulta") == [0.1, 0.2]
    finally:
        client.close()


def test_ollama_embedding_service_handles_connection_and_missing_model() -> None:
    def disconnected(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("offline", request=request)

    disconnected_client = httpx.Client(transport=httpx.MockTransport(disconnected))
    disconnected_service = OllamaEmbeddingService(client=disconnected_client)
    try:
        with pytest.raises(EmbeddingConnectionError):
            disconnected_service.embed_query("consulta")
    finally:
        disconnected_client.close()

    missing_client = httpx.Client(
        transport=httpx.MockTransport(
            lambda request: httpx.Response(404, json={"error": "model not found"})
        )
    )
    missing_service = OllamaEmbeddingService(model="missing-model", client=missing_client)
    try:
        with pytest.raises(EmbeddingModelNotFoundError, match="ollama pull missing-model"):
            missing_service.embed_query("consulta")
    finally:
        missing_client.close()


def test_ollama_embedding_service_rejects_invalid_vector_shapes() -> None:
    response = {"model": "test", "embeddings": [[0.1, 0.2], [0.3]]}
    client = httpx.Client(
        transport=httpx.MockTransport(lambda request: httpx.Response(200, json=response))
    )
    service = OllamaEmbeddingService(model="test", client=client)
    try:
        with pytest.raises(EmbeddingResponseError):
            service.embed_documents(["um", "dois"])
    finally:
        client.close()


def test_ollama_embedding_service_rejects_dimension_changes_between_calls() -> None:
    call_count = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal call_count
        call_count += 1
        dimensions = 2 if call_count == 1 else 3
        return httpx.Response(
            200,
            json={"model": "test", "embeddings": [[0.1] * dimensions]},
        )

    client = httpx.Client(transport=httpx.MockTransport(handler))
    service = OllamaEmbeddingService(model="test", client=client)
    try:
        assert len(service.embed_query("primeira consulta")) == 2
        with pytest.raises(EmbeddingResponseError, match="Dimensão do embedding mudou"):
            service.embed_query("segunda consulta")
    finally:
        client.close()


def test_chroma_indexing_is_persistent_idempotent_and_updates_changed_chunks(tmp_path: Path) -> None:
    embedder = FakeEmbeddingService()
    store = make_store(tmp_path / "chroma")
    indexer = VectorIndexService(store, embedder, batch_size=8)
    original = make_chunk_file("alpha pagamento", "beta entrega")

    first = indexer.index(original)
    second = indexer.index(original)

    assert first.added_count == 2
    assert first.updated_count == 0
    assert first.ignored_count == 0
    assert second.added_count == 0
    assert second.updated_count == 0
    assert second.ignored_count == 2
    assert store.count == 2
    assert sum(map(len, embedder.document_calls)) == 2

    modified = make_chunk_file("alpha política atualizada", "beta entrega")
    third = indexer.index(modified)
    assert third.added_count == 0
    assert third.updated_count == 1
    assert third.ignored_count == 1
    assert third.total_count == 2
    assert sum(map(len, embedder.document_calls)) == 3

    reconnected_store = make_store(tmp_path / "chroma")
    assert reconnected_store.count == 2
    retriever = ChromaVectorRetriever(reconnected_store, embedder)
    results = retriever.search("beta", top_k=5)
    assert results[0].chunk_index == 1
    assert results[0].source == "policy.docx"
    assert results[0].section == "Teste"
    assert results[0].distance is not None
    assert results[0].chunk_id == stable_chunk_id("policy.docx", 1)
    assert results[0].metadata["document_type"] == "docx"


def test_reindex_removes_stale_chunks_and_rebuild_replaces_collection(tmp_path: Path) -> None:
    embedder = FakeEmbeddingService()
    store = make_store(tmp_path / "chroma")
    indexer = VectorIndexService(store, embedder)
    indexer.index(make_chunk_file("alpha", "beta"))

    reduced = indexer.index(make_chunk_file("alpha"))
    assert reduced.ignored_count == 1
    assert reduced.removed_count == 1
    assert reduced.total_count == 1

    rebuilt = indexer.index(make_chunk_file("gamma"), rebuild=True)
    assert rebuilt.added_count == 1
    assert rebuilt.ignored_count == 0
    assert rebuilt.total_count == 1
    assert ChromaVectorRetriever(store, embedder).search("gamma", top_k=1)[0].chunk_index == 0


def test_embedding_failure_does_not_modify_existing_index(tmp_path: Path) -> None:
    embedder = FakeEmbeddingService()
    store = make_store(tmp_path / "chroma")
    indexer = VectorIndexService(store, embedder)
    indexer.index(make_chunk_file("alpha original"))
    embedder.fail = True

    with pytest.raises(EmbeddingConnectionError):
        indexer.index(make_chunk_file("alpha updated"))

    stored = store.records_for_source("policy.docx")
    assert len(stored) == 1
    assert next(iter(stored.values())).document == "alpha original"


def test_chroma_restores_source_if_a_write_operation_fails(tmp_path: Path, monkeypatch) -> None:
    embedder = FakeEmbeddingService()
    store = make_store(tmp_path / "chroma")
    indexer = VectorIndexService(store, embedder)
    indexer.index(make_chunk_file("alpha old", "beta stale"))
    previous = store.records_for_source("policy.docx")
    real_delete = store.delete
    delete_calls = 0

    def fail_once(ids):
        nonlocal delete_calls
        delete_calls += 1
        if delete_calls == 1:
            raise VectorIndexError("simulated delete failure")
        real_delete(ids)

    monkeypatch.setattr(store, "delete", fail_once)
    with pytest.raises(VectorIndexError, match="restaurados"):
        indexer.index(make_chunk_file("alpha changed"))

    restored = store.records_for_source("policy.docx")
    assert {record_id: record.document for record_id, record in restored.items()} == {
        record_id: record.document for record_id, record in previous.items()
    }


def test_vector_retriever_implements_the_evaluator_interface(tmp_path: Path) -> None:
    source = "test.docx"
    chunks = [
        ChunkRecord(source=source, section="Alpha", chunk_index=0, content="alpha rule", document_type="docx"),
        ChunkRecord(source=source, section="Beta", chunk_index=1, content="beta rule", document_type="docx"),
    ]
    from app.evaluation.schemas import ChunkCollection

    chunk_file = ChunkCollection(
        source=source,
        document_type="docx",
        chunk_count=2,
        chunk_size_chars=100,
        overlap_chars=10,
        chunks=chunks,
    )
    embedder = FakeEmbeddingService()
    store = make_store(tmp_path / "chroma")
    VectorIndexService(store, embedder).index(chunk_file)
    vector = ChromaVectorRetriever(store, embedder)
    question = DatasetQuestion(
        id="alpha-01",
        question="alpha rule",
        expected_answer="alpha rule",
        expected_section="Alpha",
        expected_source=source,
        expected_chunks=[0],
        supporting_excerpt=["alpha rule"],
        answerable=True,
    )
    dataset = QADataset(
        dataset_version=1,
        source=source,
        chunking=DatasetChunking(chunk_size_chars=100, overlap_chars=10),
        questions=[question],
    )

    vector_report = evaluate_dataset(dataset, chunks, retriever=vector)
    bm25 = BM25LexicalRetriever(chunks)
    bm25_report = evaluate_dataset(dataset, chunks, retriever=bm25)
    hybrid = HybridRetriever(bm25, vector, rrf_k=60, bm25_candidate_k=5, vector_candidate_k=5)
    hybrid_report = evaluate_dataset(dataset, chunks, retriever=hybrid)

    assert vector_report.metrics.recall_at_1 == 1
    assert bm25_report.metrics.recall_at_1 == 1
    assert vector_report.strategy.startswith("Busca vetorial")
    assert vector.search("alpha", top_k=1)[0].chunk_index == 0
    assert hybrid_report.metrics.recall_at_1 == 1
    comparison = render_comparison(bm25_report, vector_report, hybrid_report)
    assert "BM25 lexical" in comparison
    assert "ChromaDB + Ollama" in comparison
    assert "RRF (BM25 + ChromaDB)" in comparison
    assert "Melhores resultados gerais" in comparison
    assert "Resultados por seção" in comparison
