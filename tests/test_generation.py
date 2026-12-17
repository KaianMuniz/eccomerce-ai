from __future__ import annotations

import json

import httpx
import pytest

from app.generation.exceptions import (
    GenerationConnectionError,
    GenerationModelNotFoundError,
    GenerationResponseError,
    GenerationTimeoutError,
)
from app.generation.ollama import OllamaChatService


def make_client(handler) -> httpx.Client:
    return httpx.Client(transport=httpx.MockTransport(handler))


def test_ollama_chat_sends_non_streaming_schema_and_generation_options() -> None:
    requests: list[dict] = []

    def handler(request: httpx.Request) -> httpx.Response:
        payload = json.loads(request.content)
        requests.append(payload)
        return httpx.Response(
            200,
            json={
                "model": payload["model"],
                "message": {"role": "assistant", "content": '{"answer":"sim"}'},
                "done": True,
            },
        )

    client = make_client(handler)
    service = OllamaChatService(
        base_url="http://ollama.test:11434/",
        model="qwen-test",
        timeout_seconds=12,
        temperature=0.25,
        max_tokens=321,
        client=client,
    )
    try:
        result = service.chat("sistema", "pergunta", format_schema={"type": "object"})
    finally:
        client.close()

    assert result == '{"answer":"sim"}'
    assert requests[0]["model"] == "qwen-test"
    assert requests[0]["messages"] == [
        {"role": "system", "content": "sistema"},
        {"role": "user", "content": "pergunta"},
    ]
    assert requests[0]["stream"] is False
    assert requests[0]["think"] is False
    assert requests[0]["format"] == {"type": "object"}
    assert requests[0]["options"] == {"temperature": 0.25, "num_predict": 321}


def test_ollama_chat_maps_timeout_and_connection_errors() -> None:
    def timed_out(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("internal timeout", request=request)

    client = make_client(timed_out)
    try:
        with pytest.raises(GenerationTimeoutError, match="tempo limite"):
            OllamaChatService(client=client).chat("sistema", "pergunta")
    finally:
        client.close()

    def disconnected(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("internal host", request=request)

    client = make_client(disconnected)
    try:
        with pytest.raises(GenerationConnectionError, match="Não foi possível conectar"):
            OllamaChatService(client=client).chat("sistema", "pergunta")
    finally:
        client.close()


def test_ollama_chat_handles_missing_model_and_http_errors_safely() -> None:
    not_found = make_client(lambda _request: httpx.Response(404, json={"error": "model missing"}))
    try:
        with pytest.raises(GenerationModelNotFoundError):
            OllamaChatService(model="missing-model", client=not_found).chat("sistema", "pergunta")
    finally:
        not_found.close()

    server_error = make_client(lambda _request: httpx.Response(500, json={"error": "private detail"}))
    try:
        with pytest.raises(GenerationResponseError) as error:
            OllamaChatService(client=server_error).chat("sistema", "pergunta")
    finally:
        server_error.close()
    assert "private detail" not in str(error.value)


@pytest.mark.parametrize(
    "payload",
    [
        {"model": "qwen-test", "message": {"role": "assistant", "content": " "}, "done": True},
        {"model": "qwen-test", "message": {"role": "assistant", "content": "ok"}, "done": False},
        {"model": "different-model", "message": {"role": "assistant", "content": "ok"}, "done": True},
    ],
)
def test_ollama_chat_rejects_invalid_or_unexpected_responses(payload: dict) -> None:
    client = make_client(lambda _request: httpx.Response(200, json=payload))
    try:
        with pytest.raises(GenerationResponseError):
            OllamaChatService(model="qwen-test", client=client).chat("sistema", "pergunta")
    finally:
        client.close()


def test_ollama_chat_rejects_non_json_response() -> None:
    client = make_client(lambda _request: httpx.Response(200, text="not-json"))
    try:
        with pytest.raises(GenerationResponseError, match="resposta inválida"):
            OllamaChatService(client=client).chat("sistema", "pergunta")
    finally:
        client.close()
