"""Testes do cadastro, execução, histórico e revisão das avaliações."""

import pytest
from fastapi.testclient import TestClient

from ragnar.api import app
from ragnar.indexing import signature
from ragnar.query import QueryUnavailable


@pytest.fixture
def client(tmp_path, monkeypatch):
    """Inicializa uma API de teste com arquivos isolados em diretório temporário."""
    monkeypatch.setenv('RAGNAR_CONFIG', str(tmp_path / 'config.yaml'))
    monkeypatch.setenv('RAGNAR_INDEX', str(tmp_path / 'index'))
    monkeypatch.setenv('RAGNAR_EVALUATION', str(tmp_path / 'evaluation.sqlite3'))
    with TestClient(app) as client:
        yield client


def prepare_index(client):
    """Cria um manifesto compatível para os testes de avaliação simulada."""
    index = client.app.state.index
    manifest = {'collection': 'example', 'signature': signature(index.settings_store.read()), 'files': {'a.md': 'hash'}, 'chunks': 1}
    index.root.mkdir(parents=True, exist_ok=True)
    import json
    (index.root / 'manifest.json').write_text(json.dumps(manifest), encoding='utf-8')


def test_questions_runs_reviews_and_restart(client, monkeypatch):
    """Exercita perguntas, execução, revisões e persistência no banco."""
    assert client.post('/evaluation/runs').status_code == 422
    assert client.post('/evaluation/questions', json={'question': 'Qual?', 'unanswerable': True, 'expected_facts': ['algo']}).status_code == 422
    assert client.post('/evaluation/questions', json={'question': 'Qual?'}).status_code == 422
    q = client.post('/evaluation/questions', json={'question': ' Horário? ', 'expected_facts': ['Fecha às 18h'], 'reference_sources': ['a.md', 'b.md']}).json()
    missing = client.post('/evaluation/questions', json={'question': 'Telefone?', 'unanswerable': True}).json()
    assert q['question'] == 'Horário?'
    assert client.post('/evaluation/runs').status_code == 409
    prepare_index(client)
    monkeypatch.setattr('ragnar.evaluation.retrieve', lambda index, question: (index.settings_store.read(), [{'source': 'a.md', 'content': 'Fecha às 18h'}]))
    monkeypatch.setattr('ragnar.evaluation.answer', lambda settings, question, sources: 'Resposta para revisão')
    run = client.post('/evaluation/runs').json()
    assert run['status'] == 'completed'
    assert run['summary']['mean_source_recall'] == .5
    assert run['summary']['source_recall_questions'] == 1
    assert run['results'][1]['retrieval']['source_recall'] is None
    assert run['results'][0]['answer'] == 'Resposta para revisão'
    assert run['results'][0]['reviews'] == []
    url = f"/evaluation/runs/{run['id']}/results/{q['id']}/reviews"
    assert client.post(url, json={'verdict': 'correct', 'notes': 'Conferido'}).status_code == 201
    assert client.post(url, json={'verdict': 'partial'}).status_code == 201
    assert client.put('/evaluation/questions/' + q['id'], json={'question': 'Alterada', 'expected_facts': ['novo']}).status_code == 200
    assert client.delete('/evaluation/questions/' + missing['id']).status_code == 204
    assert client.delete('/evaluation/questions/' + missing['id']).status_code == 404
    from ragnar.evaluation import EvaluationStore
    reopened = EvaluationStore(client.app.state.evaluations.path)
    stored = reopened.run(run['id'])
    assert stored['results'][0]['question']['question'] == 'Horário?'
    assert len(stored['results'][0]['reviews']) == 2
    assert len(reopened.questions()) == 1
    assert client.get('/evaluation/runs/' + run['id']).status_code == 200
    assert len(client.get('/evaluation/runs').json()) == 1
    assert client.get('/evaluation/runs/inexistente').status_code == 404
    assert client.post('/evaluation/runs/inexistente/results/x/reviews', json={'verdict': 'correct'}).status_code == 404


def test_partial_run_and_configuration_change(client, monkeypatch):
    """Verifica execução parcial por erro de geração ou alteração de configuração."""
    client.post('/evaluation/questions', json={'question': 'Teste', 'reference_sources': ['a.md']})
    prepare_index(client)
    monkeypatch.setattr('ragnar.evaluation.retrieve', lambda index, question: (index.settings_store.read(), [{'source': 'a.md'}]))
    def broken(*args):
        """Simula a indisponibilidade do serviço de geração."""
        raise QueryUnavailable('Ollama indisponível')
    monkeypatch.setattr('ragnar.evaluation.answer', broken)
    run = client.post('/evaluation/runs').json()
    assert run['status'] == 'partial'
    assert run['summary']['generation_errors'] == 1
    assert run['results'][0]['retrieval']['source_recall'] == 1
    def changed(index, question):
        """Simula uma mudança de configuração durante a avaliação."""
        old = index.settings_store.read()
        new = old.model_copy(update={'top_k': 3})
        index.settings_store.write(new)
        return old, []
    monkeypatch.setattr('ragnar.evaluation.retrieve', changed)
    run = client.post('/evaluation/runs').json()
    assert run['status'] == 'partial'
    assert 'mudou durante' in run['results'][0]['retrieval_error']
