import yaml
from fastapi.testclient import TestClient

from ragnar.api import app


def test_configuration_persists_and_rejects_invalid_updates(tmp_path, monkeypatch):
    path = tmp_path / "settings" / "config.yaml"
    monkeypatch.setenv("RAGNAR_CONFIG", str(path))
    with TestClient(app) as client:
        assert client.get("/health").json() == {"status": "ok"}
        initial = client.get("/config").json()
        assert path.exists()
        initial.update(documents_path="/documentos", chunk_size=200, chunk_overlap=30)
        response = client.put("/config", json=initial)
        assert response.status_code == 200
        assert yaml.safe_load(path.read_text())["documents_path"] == "/documentos"
        invalid = dict(initial, chunk_overlap=200)
        assert client.put("/config", json=invalid).status_code == 422
        assert client.get("/config").json()["chunk_overlap"] == 30
        assert client.put("/config", json=dict(initial, unexpected=True)).status_code == 422
        assert client.put("/config", json=dict(initial, ollama_url="http://user:password@localhost:11434")).status_code == 422
        assert client.get("/docs").status_code == 200
    with TestClient(app) as client:
        assert client.get("/config").json()["documents_path"] == "/documentos"


def test_invalid_yaml_prevents_startup(tmp_path, monkeypatch):
    path = tmp_path / "config.yaml"
    path.write_text("chunk_size: 0\n", encoding="utf-8")
    monkeypatch.setenv("RAGNAR_CONFIG", str(path))
    import pytest
    from pydantic import ValidationError
    with pytest.raises(ValidationError), TestClient(app):
        pass
