from datetime import datetime
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select

from app.main import create_app
from app.models.conversation import Conversation
from app.models.message import Message


def create_conversation(
    client: TestClient,
    user_id: str = "user-1",
    title: str | None = "Conversa de teste",
) -> dict:
    payload = {"user_id": user_id}
    if title is not None:
        payload["title"] = title
    response = client.post("/conversations", json=payload)
    assert response.status_code == 201
    return response.json()


def test_create_conversation_with_default_title(client: TestClient) -> None:
    response = client.post("/conversations", json={"user_id": "user-1"})

    assert response.status_code == 201
    assert response.json()["user_id"] == "user-1"
    assert response.json()["title"] == "Nova conversa"
    assert response.json()["id"] > 0
    assert response.json()["created_at"]
    assert response.json()["updated_at"]


def test_list_conversations_is_scoped_and_sorted_by_updated_at(
    client: TestClient,
) -> None:
    first = create_conversation(client)
    second = create_conversation(client, title="Segunda conversa")
    create_conversation(client, user_id="user-2", title="Outra pessoa")

    message_response = client.post(
        f"/conversations/{first['id']}/messages?user_id=user-1",
        json={"role": "user", "content": "Atualiza a conversa mais antiga"},
    )
    assert message_response.status_code == 201

    response = client.get("/conversations", params={"user_id": "user-1"})

    assert response.status_code == 200
    assert [item["id"] for item in response.json()] == [first["id"], second["id"]]


def test_read_conversation_includes_ordered_messages(client: TestClient) -> None:
    conversation = create_conversation(client)
    client.post(
        f"/conversations/{conversation['id']}/messages?user_id=user-1",
        json={"role": "user", "content": "Olá"},
    )
    client.post(
        f"/conversations/{conversation['id']}/messages?user_id=user-1",
        json={"role": "assistant", "content": "Olá, como posso ajudar?"},
    )

    response = client.get(
        f"/conversations/{conversation['id']}",
        params={"user_id": "user-1"},
    )

    assert response.status_code == 200
    assert [message["role"] for message in response.json()["messages"]] == [
        "user",
        "assistant",
    ]
    assert [message["content"] for message in response.json()["messages"]] == [
        "Olá",
        "Olá, como posso ajudar?",
    ]


def test_save_user_message(client: TestClient) -> None:
    conversation = create_conversation(client)

    response = client.post(
        f"/conversations/{conversation['id']}/messages?user_id=user-1",
        json={"role": "user", "content": "Minha pergunta"},
    )

    assert response.status_code == 201
    assert response.json()["role"] == "user"
    assert response.json()["content"] == "Minha pergunta"
    assert response.json()["conversation_id"] == conversation["id"]


def test_save_assistant_message(client: TestClient) -> None:
    conversation = create_conversation(client)

    response = client.post(
        f"/conversations/{conversation['id']}/messages?user_id=user-1",
        json={"role": "assistant", "content": "Resposta salva"},
    )

    assert response.status_code == 201
    assert response.json()["role"] == "assistant"
    assert response.json()["content"] == "Resposta salva"


def test_adding_message_updates_conversation_timestamp(client: TestClient) -> None:
    conversation = create_conversation(client)
    original_updated_at = datetime.fromisoformat(conversation["updated_at"])

    message_response = client.post(
        f"/conversations/{conversation['id']}/messages?user_id=user-1",
        json={"role": "user", "content": "Nova mensagem"},
    )
    detail_response = client.get(
        f"/conversations/{conversation['id']}",
        params={"user_id": "user-1"},
    )

    assert message_response.status_code == 201
    assert detail_response.status_code == 200
    updated_at = datetime.fromisoformat(detail_response.json()["updated_at"])
    assert updated_at > original_updated_at


def test_delete_conversation_cascades_to_messages(
    client: TestClient,
    app,
) -> None:
    conversation = create_conversation(client)
    client.post(
        f"/conversations/{conversation['id']}/messages?user_id=user-1",
        json={"role": "user", "content": "Será removida"},
    )

    response = client.delete(
        f"/conversations/{conversation['id']}",
        params={"user_id": "user-1"},
    )

    assert response.status_code == 204
    with app.state.session_factory() as session:
        message_count = session.scalar(select(func.count()).select_from(Message))
    assert message_count == 0


def test_user_cannot_access_another_users_conversation(client: TestClient) -> None:
    conversation = create_conversation(client, user_id="owner")

    read_response = client.get(
        f"/conversations/{conversation['id']}",
        params={"user_id": "other-user"},
    )
    message_response = client.post(
        f"/conversations/{conversation['id']}/messages?user_id=other-user",
        json={"role": "user", "content": "Acesso indevido"},
    )
    delete_response = client.delete(
        f"/conversations/{conversation['id']}",
        params={"user_id": "other-user"},
    )

    assert read_response.status_code == 404
    assert message_response.status_code == 404
    assert delete_response.status_code == 404
    assert client.get(
        f"/conversations/{conversation['id']}",
        params={"user_id": "owner"},
    ).status_code == 200


def test_missing_conversation_returns_404(client: TestClient) -> None:
    assert client.get("/conversations/9999", params={"user_id": "user-1"}).status_code == 404
    assert client.post(
        "/conversations/9999/messages?user_id=user-1",
        json={"role": "user", "content": "Mensagem"},
    ).status_code == 404
    assert client.delete("/conversations/9999", params={"user_id": "user-1"}).status_code == 404


@pytest.mark.parametrize(
    "payload",
    [
        {"role": "user", "content": ""},
        {"role": "user", "content": " \t\n "},
        {"role": "system", "content": "Role não permitida"},
    ],
)
def test_reject_invalid_message_payloads(client: TestClient, payload: dict) -> None:
    conversation = create_conversation(client)

    response = client.post(
        f"/conversations/{conversation['id']}/messages?user_id=user-1",
        json=payload,
    )

    assert response.status_code == 422


def test_conversation_persists_after_app_and_session_recreation(
    database_path: Path,
) -> None:
    first_app = create_app(database_path=database_path)
    with TestClient(first_app) as first_client:
        conversation = create_conversation(first_client, title="Persistente")
        with first_app.state.session_factory() as first_session:
            assert first_session.get(Conversation, conversation["id"]) is not None
        with first_app.state.session_factory() as recreated_session:
            assert recreated_session.get(Conversation, conversation["id"]) is not None

    second_app = create_app(database_path=database_path)
    with TestClient(second_app) as second_client:
        response = second_client.get(
            f"/conversations/{conversation['id']}",
            params={"user_id": "user-1"},
        )

    assert response.status_code == 200
    assert response.json()["title"] == "Persistente"
