from __future__ import annotations

from app.rag import ask


def test_rag_cli_shows_safe_error_without_traceback(monkeypatch, capsys) -> None:
    def fail_to_build_pipeline():
        raise RuntimeError("private internal detail")

    monkeypatch.setattr(ask, "create_default_pipeline", fail_to_build_pipeline)

    exit_code = ask.main(["--question", "pergunta"])
    captured = capsys.readouterr()

    assert exit_code == 2
    assert "Não foi possível responder agora" in captured.err
    assert "private internal detail" not in captured.err
    assert "Traceback" not in captured.err
