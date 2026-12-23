from __future__ import annotations

import logging
from collections.abc import Callable, Sequence
from typing import Any, Protocol

from pydantic import ValidationError

from app.core.config import settings
from app.evaluation.schemas import RetrievedChunk
from app.generation.exceptions import GenerationError
from app.generation.schemas import StructuredRAGOutput
from app.rag.context import ContextBuilder
from app.rag.prompts import SYSTEM_PROMPT, build_user_prompt
from app.rag.schemas import RAGAnswer, RAGContextSource, RAGQuery, SourceReference

logger = logging.getLogger(__name__)
_ABSTENTION = "Não encontrei informações documentais suficientes nas políticas disponíveis para responder com segurança."


class SearchRetriever(Protocol):
    def search(self, query: str, top_k: int = 5) -> list[RetrievedChunk]: ...


class ChatGenerator(Protocol):
    model: str

    def chat(
        self,
        system_prompt: str,
        user_prompt: str,
        *,
        format_schema: dict[str, Any] | None = None,
    ) -> str: ...


class RAGOutputError(RuntimeError):
    """O modelo não produziu o formato estruturado exigido pelo pipeline."""


class RAGPipeline:
    """Coordinates hybrid retrieval, bounded context assembly, and local generation."""

    def __init__(
        self,
        retriever: SearchRetriever,
        generator: ChatGenerator,
        *,
        context_builder: ContextBuilder | None = None,
        retrieval_top_k: int | None = None,
        close_callbacks: Sequence[Callable[[], None]] = (),
    ) -> None:
        self.retriever = retriever
        self.generator = generator
        self.context_builder = context_builder or ContextBuilder()
        self.retrieval_top_k = (
            settings.rag_retrieval_top_k if retrieval_top_k is None else retrieval_top_k
        )
        if self.retrieval_top_k < 1:
            raise ValueError("retrieval_top_k precisa ser maior que zero")
        self._close_callbacks = list(close_callbacks)
        self._closed = False

    @property
    def model(self) -> str:
        return self.generator.model

    @property
    def retrieval_strategy(self) -> str:
        return str(getattr(self.retriever, "strategy_description", "Retriever híbrido configurado"))

    def _abstention(
        self,
        question: str,
        *,
        context_sources: Sequence[RAGContextSource] = (),
        citation_validation_passed: bool = True,
        citation_validation_issue: str | None = None,
    ) -> RAGAnswer:
        return RAGAnswer(
            question=question,
            answer=_ABSTENTION,
            references=[],
            context_sources=list(context_sources),
            abstained=True,
            response_status="abstained",
            citation_validation_passed=citation_validation_passed,
            citation_validation_issue=citation_validation_issue,
            model=self.model,
            retrieval_strategy=self.retrieval_strategy,
        )

    @staticmethod
    def _reference(source: RAGContextSource) -> SourceReference:
        return SourceReference(
            source_id=source.source_id,
            source=source.source,
            chunk_index=source.chunk_index,
            section=source.section,
            document_type=source.document_type,
            retrieval_score=source.retrieval_score,
            metadata=source.metadata,
        )

    def answer(self, question: str) -> RAGAnswer:
        query = RAGQuery(question=question).question
        hits = self.retriever.search(query, top_k=self.retrieval_top_k)
        context = self.context_builder.build(hits)
        if not context.sources:
            return self._abstention(query)

        try:
            raw_output = self.generator.chat(
                SYSTEM_PROMPT,
                build_user_prompt(query, context.text),
                format_schema=StructuredRAGOutput.model_json_schema(),
            )
            generated = StructuredRAGOutput.model_validate_json(raw_output)
        except GenerationError as exc:
            logger.error("Falha interna durante a geração de resposta RAG (%s)", type(exc).__name__)
            raise
        except (ValidationError, ValueError, TypeError) as exc:
            logger.error("O modelo retornou saída RAG fora do esquema (%s)", type(exc).__name__)
            raise RAGOutputError(
                "O modelo não retornou uma resposta no formato estruturado esperado."
            ) from exc

        source_by_id = {source.source_id: source for source in context.sources}
        unknown_ids = set(generated.source_ids) - source_by_id.keys()
        # These checks establish ID membership only. Semantic entailment and
        # citation necessity remain separately judged; RRF scores do not prove it.
        if unknown_ids:
            logger.warning("Resposta RAG recusada por referências ausentes ou desconhecidas")
            logger.debug("IDs não validados pelo contexto: %s", sorted(unknown_ids))
            issue = "unknown_source_id" if unknown_ids else "missing_source_id"
            return self._abstention(
                query,
                context_sources=context.sources,
                citation_validation_passed=False,
                citation_validation_issue=issue,
            )

        references = [
            self._reference(source_by_id[source_id]) for source_id in generated.source_ids
        ]
        return RAGAnswer(
            question=query,
            answer=generated.answer,
            references=references,
            context_sources=context.sources,
            abstained=generated.response_status != "answered",
            response_status=generated.response_status,
            model=self.model,
            retrieval_strategy=self.retrieval_strategy,
        )

    def close(self) -> None:
        if self._closed:
            return
        self._closed = True
        for close in reversed(self._close_callbacks):
            close()

    def __enter__(self) -> RAGPipeline:
        return self

    def __exit__(self, *_: object) -> None:
        self.close()
