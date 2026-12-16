from __future__ import annotations

import math
from collections.abc import Sequence

import httpx
from pydantic import BaseModel, ValidationError, field_validator

from app.core.config import settings
from app.embeddings.exceptions import (
    EmbeddingConnectionError,
    EmbeddingModelNotFoundError,
    EmbeddingResponseError,
    EmbeddingError,
)


class OllamaEmbeddingResponse(BaseModel):
    model: str
    embeddings: list[list[float]]

    @field_validator("embeddings")
    @classmethod
    def validate_vectors(cls, vectors: list[list[float]]) -> list[list[float]]:
        dimensions = {len(vector) for vector in vectors}
        if not vectors or 0 in dimensions or len(dimensions) != 1:
            raise ValueError("Ollama retornou vetores vazios ou com dimensões diferentes")
        if any(not math.isfinite(value) for vector in vectors for value in vector):
            raise ValueError("Ollama retornou valores não finitos em um embedding")
        return vectors


class OllamaEmbeddingService:
    """Cliente do endpoint local /api/embed do Ollama; não baixa modelos."""

    def __init__(
        self,
        *,
        base_url: str | None = None,
        model: str | None = None,
        timeout_seconds: float | None = None,
        client: httpx.Client | None = None,
    ) -> None:
        self.base_url = (base_url or settings.ollama_base_url).rstrip("/")
        self.model = model or settings.embedding_model
        self.timeout_seconds = (
            settings.ollama_timeout_seconds if timeout_seconds is None else timeout_seconds
        )
        if self.timeout_seconds <= 0:
            raise ValueError("timeout_seconds precisa ser maior que zero")
        self._client = client or httpx.Client(timeout=self.timeout_seconds)
        self._owns_client = client is None
        self._dimension: int | None = None

    def embed_documents(self, texts: Sequence[str]) -> list[list[float]]:
        if not texts:
            return []
        if any(not isinstance(text, str) or not text.strip() for text in texts):
            raise ValueError("Cada texto a ser incorporado precisa conter caracteres")

        try:
            response = self._client.post(
                f"{self.base_url}/api/embed",
                json={"model": self.model, "input": list(texts), "truncate": False},
                timeout=self.timeout_seconds,
            )
        except (httpx.ConnectError, httpx.TimeoutException) as exc:
            raise EmbeddingConnectionError(
                f"Não foi possível conectar ao Ollama em {self.base_url}: {exc}"
            ) from exc
        except httpx.RequestError as exc:
            raise EmbeddingConnectionError(f"Falha na chamada ao Ollama: {exc}") from exc

        if response.status_code == 404:
            raise EmbeddingModelNotFoundError(
                f"Modelo {self.model!r} não encontrado no Ollama. Instale-o com: ollama pull {self.model}"
            )
        if response.is_error:
            detail = self._error_detail(response)
            raise EmbeddingError(
                f"Ollama respondeu HTTP {response.status_code} ao gerar embeddings: {detail}"
            )

        try:
            payload = OllamaEmbeddingResponse.model_validate(response.json())
        except (ValueError, ValidationError) as exc:
            raise EmbeddingResponseError(f"Resposta inválida do Ollama: {exc}") from exc

        if payload.model != self.model:
            raise EmbeddingResponseError(
                f"Ollama respondeu com o modelo {payload.model!r}; era esperado {self.model!r}"
            )
        if len(payload.embeddings) != len(texts):
            raise EmbeddingResponseError(
                f"Ollama retornou {len(payload.embeddings)} vetores para {len(texts)} textos"
            )
        dimension = len(payload.embeddings[0])
        if self._dimension is not None and dimension != self._dimension:
            raise EmbeddingResponseError(
                f"Dimensão do embedding mudou de {self._dimension} para {dimension} durante a execução"
            )
        self._dimension = dimension
        return payload.embeddings

    def embed_query(self, text: str) -> list[float]:
        vectors = self.embed_documents([text])
        return vectors[0]

    @staticmethod
    def _error_detail(response: httpx.Response) -> str:
        try:
            body = response.json()
            if isinstance(body, dict) and body.get("error"):
                return str(body["error"])
        except ValueError:
            pass
        return response.text[:500] or "sem detalhes"

    def close(self) -> None:
        if self._owns_client:
            self._client.close()

    def __enter__(self) -> OllamaEmbeddingService:
        return self

    def __exit__(self, *_: object) -> None:
        self.close()
