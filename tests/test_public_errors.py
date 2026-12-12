import logging

from fastapi.testclient import TestClient

from chessbuilder.main import app


def test_failure_is_logged_without_exposing_details(monkeypatch, caplog):
    def fail(*args, **kwargs):
        raise ValueError("internal-test-marker")

    monkeypatch.setattr("chessbuilder.importer.sync", fail)
    with caplog.at_level(logging.WARNING):
        response = TestClient(app).post("/api/import/sync", json={"source": "lichess", "username": "player"})
    assert response.status_code == 502
    assert "internal-test-marker" not in response.text
    assert "internal-test-marker" in caplog.text


def test_validation_does_not_echo_input(caplog):
    response = TestClient(app).get("/api/dashboard?account_id=internal-test-marker")
    assert response.status_code == 422
    assert "internal-test-marker" not in response.text
    assert "internal-test-marker" not in caplog.text
    assert "account_id" in caplog.text


def test_unexpected_failure_is_recorded(monkeypatch, caplog):
    def fail():
        raise RuntimeError("unexpected-test-marker")

    monkeypatch.setattr("chessbuilder.main.connect", fail)
    response = TestClient(app, raise_server_exceptions=False).get("/api/health")
    assert response.status_code == 500
    assert "unexpected-test-marker" not in response.text
    assert "unexpected-test-marker" in caplog.text


def test_import_with_partial_failure_keeps_details_in_logs(monkeypatch, caplog):
    def partial(*args):
        return {"added": 1, "skipped": 2, "errors": [{"error": "partial-test-marker"}]}

    monkeypatch.setattr("chessbuilder.importer.sync", partial)
    response = TestClient(app).post("/api/import/sync", json={"source": "lichess", "username": "player"})
    assert response.status_code == 200
    assert response.json()["added"] == 1
    assert len(response.json()["errors"]) == 1
    assert "partial-test-marker" not in response.text
    assert "partial-test-marker" in caplog.text
