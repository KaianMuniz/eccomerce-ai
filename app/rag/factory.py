from __future__ import annotations

from app.core.config import settings
from app.embeddings.ollama import OllamaEmbeddingService
from app.evaluation.hybrid import HybridRetriever
from app.evaluation.loader import load_chunks
from app.evaluation.retrieval import BM25LexicalRetriever
from app.generation.ollama import OllamaChatService
from app.rag.pipeline import RAGPipeline
from app.rag.vector_retriever import ChromaVectorRetriever
from app.rag.vector_store import ChromaVectorStore


def create_default_pipeline() -> RAGPipeline:
    """Assemble the existing persistent index, hybrid retriever, and Ollama generator."""
    chunks = load_chunks()
    store = ChromaVectorStore(create=False)
    embedding_service = OllamaEmbeddingService()
    generation_service: OllamaChatService | None = None
    try:
        vector_retriever = ChromaVectorRetriever(store, embedding_service)
        hybrid_retriever = HybridRetriever(
            BM25LexicalRetriever(chunks.chunks),
            vector_retriever,
            rrf_k=settings.hybrid_rrf_k,
            bm25_candidate_k=settings.hybrid_bm25_candidate_k,
            vector_candidate_k=settings.hybrid_vector_candidate_k,
        )
        generation_service = OllamaChatService()
        return RAGPipeline(
            hybrid_retriever,
            generation_service,
            close_callbacks=(embedding_service.close, generation_service.close),
        )
    except Exception:
        embedding_service.close()
        if generation_service is not None:
            generation_service.close()
        raise
