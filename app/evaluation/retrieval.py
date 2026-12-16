from __future__ import annotations

import math
import re
import unicodedata
from collections import Counter
from typing import Protocol, Sequence

from app.evaluation.schemas import ChunkRecord, RetrievedChunk

_TOKEN_PATTERN = re.compile(r"[a-z0-9]+")
_PORTUGUESE_STOPWORDS = frozenset(
    "a ao aos aquela aquelas aquele aqueles aquilo as ate com como da das de dela delas "
    "dele deles depois do dos e ela elas ele eles em entre essa essas esse esses esta estas "
    "este estes eu foi foram ha isso isto ja lhe lhes mais mas me mesmo meu minha muito na "
    "nas nem nesse nesta neste nos nossa nossas nosso nossos num numa o os ou para pela "
    "pelas pelo pelos por qual quando que quem se sem seu sua suas seus so sobre sua tambem "
    "te tem tendo ter teu tua tuas um uma umas uns voce voces".split()
)


class Retriever(Protocol):
    """Contrato comum dos mecanismos lexicais, vetoriais e híbridos."""

    def search(self, query: str, top_k: int = 5) -> list[RetrievedChunk]: ...


def tokenize(text: str) -> list[str]:
    normalized = unicodedata.normalize("NFKD", text.casefold())
    without_marks = "".join(char for char in normalized if not unicodedata.combining(char))
    return [
        token
        for token in _TOKEN_PATTERN.findall(without_marks)
        if token not in _PORTUGUESE_STOPWORDS and len(token) > 1
    ]


class BM25LexicalRetriever:
    """Ranking lexical BM25 local; não calcula similaridade semântica."""

    strategy_description = (
        "BM25 lexical local (k1=1.5, b=0.75): tokeniza palavras, normaliza caixa e acentos, "
        "remove stopwords portuguesas. Não usa embeddings nem representa busca semântica."
    )

    def __init__(
        self,
        chunks: Sequence[ChunkRecord],
        *,
        k1: float = 1.5,
        b: float = 0.75,
    ) -> None:
        if not chunks:
            raise ValueError("A busca requer pelo menos um chunk")
        if k1 <= 0 or not 0 <= b <= 1:
            raise ValueError("Parâmetros BM25 inválidos")
        self._chunks = list(chunks)
        self._k1 = k1
        self._b = b
        self._tokens = [tokenize(chunk.content) for chunk in self._chunks]
        self._term_frequencies = [Counter(tokens) for tokens in self._tokens]
        self._document_frequencies: Counter[str] = Counter()
        for frequencies in self._term_frequencies:
            self._document_frequencies.update(frequencies.keys())
        self._average_length = sum(map(len, self._tokens)) / len(self._tokens)

    def search(self, query: str, top_k: int = 5) -> list[RetrievedChunk]:
        if top_k < 1:
            raise ValueError("top_k precisa ser maior que zero")
        query_terms = set(tokenize(query))
        if not query_terms:
            return []

        document_count = len(self._chunks)
        scored: list[tuple[float, ChunkRecord]] = []
        for chunk, frequencies, tokens in zip(
            self._chunks, self._term_frequencies, self._tokens, strict=True
        ):
            document_length = len(tokens)
            score = 0.0
            for term in query_terms:
                term_frequency = frequencies.get(term, 0)
                if not term_frequency:
                    continue
                doc_frequency = self._document_frequencies[term]
                inverse_document_frequency = math.log(
                    1.0 + (document_count - doc_frequency + 0.5) / (doc_frequency + 0.5)
                )
                denominator = term_frequency + self._k1 * (
                    1.0 - self._b + self._b * document_length / self._average_length
                )
                score += inverse_document_frequency * (
                    term_frequency * (self._k1 + 1.0) / denominator
                )
            if score > 0:
                scored.append((score, chunk))

        scored.sort(key=lambda item: (-item[0], item[1].chunk_index))
        return [
            RetrievedChunk(
                chunk_index=chunk.chunk_index,
                score=score,
                section=chunk.section,
                content=chunk.content,
                source=chunk.source,
                document_type=chunk.document_type,
                metadata={
                    "source": chunk.source,
                    "section": chunk.section,
                    "chunk_index": chunk.chunk_index,
                    "document_type": chunk.document_type,
                },
            )
            for score, chunk in scored[:top_k]
        ]
