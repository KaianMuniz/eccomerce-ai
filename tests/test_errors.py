import logging

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.main import create_app


def test_unexpected_errors_are_logged_and_hidden_from_client(caplog) -> None:
    application: FastAPI = create_app()

    async def fail_for_test() -> None:
        raise RuntimeError("detalhe interno confidencial")

    application.add_api_route("/test-error", fail_for_test, methods=["GET"])
    client = TestClient(application, raise_server_exceptions=False)

    with caplog.at_level(logging.ERROR, logger="app.main"):
        response = client.get("/test-error")

    assert response.status_code == 500
    assert response.json() == {"detail": "Ocorreu um erro inesperado."}
    assert "detalhe interno confidencial" not in response.text
    assert "detalhe interno confidencial" in caplog.text
