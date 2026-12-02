"""Testes da API de configuração, persistência e importação e exportação."""

import yaml
from fastapi.testclient import TestClient

from ragnar.api import app


def test_configuration_persists_and_rejects_invalid_updates(tmp_path, monkeypatch):
    """Verifica persistência, validação e restauração da configuração após reinício."""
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
    """Verifica que uma configuração inválida impede o início da API."""
    path = tmp_path / "config.yaml"
    path.write_text("chunk_size: 0\n", encoding="utf-8")
    monkeypatch.setenv("RAGNAR_CONFIG", str(path))
    import pytest
    from pydantic import ValidationError
    with pytest.raises(ValidationError), TestClient(app):
        pass


def test_configuration_import_export_requires_complete_valid_configuration(tmp_path, monkeypatch):
    """Verifica importação e exportação sem aplicar arquivos inválidos."""
    monkeypatch.setenv('RAGNAR_CONFIG', str(tmp_path / 'config.yaml'))
    monkeypatch.setenv('RAGNAR_INDEX', str(tmp_path / 'index'))
    with TestClient(app) as client:
        original = client.get('/config').json()
        for file_format in ('json', 'yaml'):
            exported = client.get(f'/config/export/{file_format}')
            assert exported.status_code == 200
            parsed = client.post('/config/parse', json={'format': file_format, 'content': exported.text})
            assert parsed.status_code == 200
            assert parsed.json() == original
        assert client.post('/config/parse', json={'format': 'yaml', 'content': 'chunk_size: 1'}).status_code == 422
        assert client.post('/config/parse', json={'format': 'json', 'content': '{'}).status_code == 422
        invalid = dict(original, chunk_overlap=original['chunk_size'])
        import json
        assert client.post('/config/parse', json={'format': 'json', 'content': json.dumps(invalid)}).status_code == 422
        assert client.get('/config').json() == original
