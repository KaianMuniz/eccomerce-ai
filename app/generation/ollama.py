from __future__ import annotations

import logging
from typing import Any

import httpx
from pydantic import ValidationError

from app.core.config import settings
from app.generation.exceptions import (
    GenerationConnectionError,
    GenerationModelNotFoundError,
    GenerationResponseError,
    GenerationTimeoutError,
)
from app.generation.schemas import ChatMessage, OllamaChatResponse

logger = logging.getLogger(__name__)


class OllamaChatService:
    """Cliente HTTP local para o endpoint de chat do Ollama; não instala modelos."""

    def __init__(
        self,
        *,
        base_url: str | None = None,
        model: str | None = None,
        timeout_seconds: float | None = None,
        temperature: float | None = None,
        max_tokens: int | None = None,
        client: httpx.Client | None = None,
    ) -> None:
        self.base_url = (base_url or settings.ollama_base_url).rstrip("/")
        self.model = model or settings.generation_model
        self.timeout_seconds = (
            settings.generation_timeout_seconds if timeout_seconds is None else timeout_seconds
        )
        self.temperature = (
            settings.generation_temperature if temperature is None else temperature
        )
        self.max_tokens = settings.generation_max_tokens if max_tokens is None else max_tokens
        if self.timeout_seconds <= 0:
            raise ValueError("timeout_seconds precisa ser maior que zero")
        if not 0 <= self.temperature <= 2:
            raise ValueError("temperature precisa estar entre 0 e 2")
        if self.max_tokens < 1:
            raise ValueError("max_tokens precisa ser maior que zero")
        self._client = client or httpx.Client(timeout=self.timeout_seconds)
        self._owns_client = client is None

    def chat(
        self,
        system_prompt: str,
        user_prompt: str,
        *,
        format_schema: dict[str, Any] | None = None,
    ) -> str:
        messages = [
            ChatMessage(role="system", content=system_prompt),
            ChatMessage(role="user", content=user_prompt),
        ]
        payload: dict[str, Any] = {
            "model": self.model,
            "messages": [message.model_dump() for message in messages],
            "stream": False,
            # Qwen3.5 can route its output into a separate thinking field;
            # the RAG contract consumes only the structured answer content.
            "think": False,
            "options": {
                "temperature": self.temperature,
                "num_predict": self.max_tokens,
            },
        }
        if format_schema is not None:
            payload["format"] = format_schema

        try:
            response = self._client.post(
                f"{self.base_url}/api/chat",
                json=payload,
                timeout=self.timeout_seconds,
            )
        except httpx.TimeoutException as exc:
            raise GenerationTimeoutError(
                "A geração excedeu o tempo limite configurado para o Ollama."
            ) from exc
        except httpx.ConnectError as exc:
            raise GenerationConnectionError(
                "Não foi possível conectar ao serviço local de geração."
            ) from exc
        except httpx.RequestError as exc:
            raise GenerationConnectionError(
                "Falha de comunicação com o serviço local de geração."
            ) from exc

        if response.status_code == 404:
            logger.warning("Ollama não encontrou o modelo de geração configurado: %s", self.model)
            raise GenerationModelNotFoundError(
                f"O modelo de geração {self.model!r} não está disponível no Ollama."
            )
        if response.is_error:
            logger.error("Ollama respondeu HTTP %s para o modelo de geração %s", response.status_code, self.model)
            logger.debug("Detalhe interno retornado pelo Ollama: %s", self._error_detail(response))
            raise GenerationResponseError(
                f"O serviço local de geração retornou HTTP {response.status_code}."
            )

        try:
            result = OllamaChatResponse.model_validate(response.json())
        except (ValueError, ValidationError) as exc:
            logger.error("Ollama retornou um envelope de chat inválido (%s)", type(exc).__name__)
            raise GenerationResponseError(
                "O serviço local de geração retornou uma resposta inválida."
            ) from exc

        if result.model != self.model:
            raise GenerationResponseError(
                "O serviço local de geração respondeu com um modelo diferente do configurado."
            )
        if not result.done:
            raise GenerationResponseError(
                "O serviço local de geração não concluiu a resposta."
            )
        return result.message.content

    @staticmethod
    def _error_detail(response: httpx.Response) -> str:
        try:
            body = response.json()
            if isinstance(body, dict) and body.get("error"):
                return str(body["error"])[:500]
        except ValueError:
            pass
        return response.text[:500] or "sem detalhes"

    def close(self) -> None:
        if self._owns_client:
            self._client.close()

    def __enter__(self) -> OllamaChatService:
        return self

    def __exit__(self, *_: object) -> None:
        self.close()
