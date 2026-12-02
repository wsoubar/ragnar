"""Testes de recuperação semântica e geração de respostas com fontes."""

from dataclasses import replace
import time

from fastapi.testclient import TestClient
from haystack.dataclasses import ChatMessage

from ragnar.api import app


class DocumentEmbedder:
    """Simula embeddings de documentos para os testes de consulta."""
    def __init__(self, **kwargs):
        pass

    def run(self, documents):
        """Busca uma execução persistida pelo identificador."""
        return {'documents': [replace(doc, embedding=[1.0, 2.0, 3.0]) for doc in documents]}


class TextEmbedder:
    """Simula o embedding da pergunta para os testes de consulta."""
    def __init__(self, **kwargs):
        pass

    def run(self, text):
        """Busca uma execução persistida pelo identificador."""
        return {'embedding': [1.0, 2.0, 3.0]}


class Generator:
    """Simula a geração e registra as mensagens enviadas ao modelo."""
    messages = None

    def __init__(self, **kwargs):
        pass

    def run(self, messages):
        """Busca uma execução persistida pelo identificador."""
        Generator.messages = messages
        return {'replies': [ChatMessage.from_assistant('A biblioteca fecha às 18h. [1]')]}


def wait_index(client):
    """Aguarda uma indexação bem-sucedida ou sinaliza falha no teste."""
    for _ in range(200):
        state = client.get('/index').json()
        if state['status'] != 'running':
            assert state['status'] == 'succeeded', state
            return
        time.sleep(.05)
    raise AssertionError('Indexação não terminou')


def test_retrieval_and_answer_with_sources(tmp_path, monkeypatch):
    """Verifica recuperação, fontes, resposta e incompatibilidade do índice."""
    monkeypatch.setenv('RAGNAR_CONFIG', str(tmp_path / 'config.yaml'))
    monkeypatch.setenv('RAGNAR_INDEX', str(tmp_path / 'index'))
    monkeypatch.setattr('ragnar.indexing.OllamaDocumentEmbedder', DocumentEmbedder)
    monkeypatch.setattr('ragnar.query.OllamaTextEmbedder', TextEmbedder)
    monkeypatch.setattr('ragnar.query.OllamaChatGenerator', Generator)
    docs = tmp_path / 'docs'
    docs.mkdir()
    (docs / 'horario.md').write_text('A biblioteca fecha às 18h.', encoding='utf-8')
    with TestClient(app) as client:
        assert client.post('/retrieve', json={'question': 'Quando fecha?'}).status_code == 409
        assert client.post('/ask', json={'question': '  '}).status_code == 422
        config = client.get('/config').json()
        config.update(documents_path=str(docs), embedding_model='fake', generation_model='fake-gen')
        client.put('/config', json=config)
        client.post('/index')
        wait_index(client)
        result = client.post('/retrieve', json={'question': 'Quando fecha?'})
        assert result.status_code == 200, result.text
        source = result.json()['sources'][0]
        assert source['source'] == 'horario.md'
        assert source['start_line'] == 1 and source['content'] == 'A biblioteca fecha às 18h.'
        result = client.post('/ask', json={'question': 'Quando fecha?'})
        assert result.status_code == 200, result.text
        assert result.json()['answer'].endswith('[1]')
        assert result.json()['sources'][0]['source'] == 'horario.md'
        assert 'não confiáveis' in Generator.messages[0].text
        config['embedding_model'] = 'diferente'
        client.put('/config', json=config)
        assert client.post('/retrieve', json={'question': 'Quando fecha?'}).status_code == 409


def test_empty_index_and_model_errors(tmp_path, monkeypatch):
    """Verifica índice vazio e tratamento de falhas dos modelos."""
    monkeypatch.setenv('RAGNAR_CONFIG', str(tmp_path / 'config.yaml'))
    monkeypatch.setenv('RAGNAR_INDEX', str(tmp_path / 'index'))
    monkeypatch.setattr('ragnar.indexing.OllamaDocumentEmbedder', DocumentEmbedder)
    monkeypatch.setattr('ragnar.query.OllamaTextEmbedder', TextEmbedder)
    folder = tmp_path / 'docs'
    folder.mkdir()
    with TestClient(app) as client:
        config = client.get('/config').json()
        config.update(documents_path=str(folder), embedding_model='fake')
        client.put('/config', json=config)
        client.post('/index')
        wait_index(client)
        result = client.post('/ask', json={'question': 'Algo?'})
        assert result.status_code == 200
        assert result.json()['sources'] == []
        assert 'evidência suficiente' in result.json()['answer']
        (folder / 'a.txt').write_text('algo', encoding='utf-8')
        client.post('/index')
        wait_index(client)
        assert client.post('/ask', json={'question': 'Algo?'}).status_code == 409
        config['generation_model'] = 'fake-gen'
        client.put('/config', json=config)
        class BrokenGenerator:
            """Simula uma falha interna do gerador."""
            def __init__(self, **kwargs):
                pass
            def run(self, messages):
                """Busca uma execução persistida pelo identificador."""
                raise RuntimeError('erro interno secreto')
        monkeypatch.setattr('ragnar.query.OllamaChatGenerator', BrokenGenerator)
        result = client.post('/ask', json={'question': 'Algo?'})
        assert result.status_code == 502
        assert 'secreto' not in result.text
        class BrokenEmbedder(TextEmbedder):
            """Simula uma falha na geração de embeddings."""
            def run(self, text):
                """Busca uma execução persistida pelo identificador."""
                raise RuntimeError('erro interno secreto')
        monkeypatch.setattr('ragnar.query.OllamaTextEmbedder', BrokenEmbedder)
        result = client.post('/retrieve', json={'question': 'Algo?'})
        assert result.status_code == 502
        assert 'secreto' not in result.text
