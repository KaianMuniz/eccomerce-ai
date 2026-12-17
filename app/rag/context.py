from __future__ import annotations

import json
from typing import Any

from app.core.config import settings
from app.evaluation.schemas import RetrievedChunk
from app.rag.schemas import RAGContext, RAGContextSource


class ContextBuilder:
    """Selects a ranked, bounded set of source chunks for a generation request."""

    def __init__(
        self,
        *,
        max_chunks: int | None = None,
        max_chars: int | None = None,
    ) -> None:
        self.max_chunks = settings.rag_max_context_chunks if max_chunks is None else max_chunks
        self.max_chars = settings.rag_max_context_chars if max_chars is None else max_chars
        if self.max_chunks < 1:
            raise ValueError("max_chunks precisa ser maior que zero")
        if self.max_chars < 1:
            raise ValueError("max_chars precisa ser maior que zero")

    @staticmethod
    def _identity(chunk: RetrievedChunk) -> tuple[str, int]:
        source = chunk.source or str(chunk.metadata.get("source", "")) or chunk.chunk_id or ""
        return source, chunk.chunk_index

    @staticmethod
    def _metadata(chunk: RetrievedChunk) -> dict[str, Any]:
        metadata = dict(chunk.metadata)
        for key in ("source", "section", "chunk_index", "document_type"):
            metadata.pop(key, None)
        return metadata

    @staticmethod
    def _serialize(sources: list[RAGContextSource]) -> str:
        return json.dumps(
            [source.model_dump(mode="json") for source in sources],
            ensure_ascii=False,
            separators=(",", ":"),
            default=str,
        )

    def build(self, chunks: list[RetrievedChunk]) -> RAGContext:
        """Keep retriever order, drop duplicate records and enforce a character budget."""
        selected: list[RAGContextSource] = []
        seen_identities: set[tuple[str, int]] = set()
        seen_content: set[tuple[str, str | None, str]] = set()

        for chunk in chunks:
            content = chunk.content
            if not content.strip():
                continue
            identity = self._identity(chunk)
            if identity in seen_identities:
                continue

            source = (
                chunk.source
                or str(chunk.metadata.get("source", ""))
                or chunk.chunk_id
                or "fonte-sem-identificacao"
            )
            section = chunk.section or str(chunk.metadata.get("section", "")) or None
            normalized_content = " ".join(content.casefold().split())
            content_identity = (source, section, normalized_content)
            if content_identity in seen_content:
                seen_identities.add(identity)
                continue

            candidate = RAGContextSource(
                source_id=f"S{len(selected) + 1}",
                source=source,
                chunk_index=chunk.chunk_index,
                section=section,
                document_type=chunk.document_type
                or str(chunk.metadata.get("document_type", ""))
                or None,
                retrieval_score=chunk.score,
                metadata=self._metadata(chunk),
                content=content,
            )
            proposed = [*selected, candidate]
            serialized = self._serialize(proposed)
            if len(serialized) > self.max_chars:
                # Lower ranked chunks can still fit if the leading chunk is unusually large.
                continue

            selected.append(candidate)
            seen_identities.add(identity)
            seen_content.add(content_identity)
            if len(selected) >= self.max_chunks:
                break

        text = self._serialize(selected) if selected else "[]"
        return RAGContext(text=text, sources=selected, character_count=len(text))
