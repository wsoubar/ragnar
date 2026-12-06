"""Testes do ciclo de indexação, falhas e acesso concorrente."""

import time
from dataclasses import replace

from fastapi.testclient import TestClient
from haystack_integrations.document_stores.chroma import ChromaDocumentStore

from ragnar.api import app


class FakeEmbedder:
    """Simula embeddings de documentos sem depender do Ollama."""
    def __init__(self, **kwargs):
        pass

    def run(self, documents):
        """Busca uma execução persistida pelo identificador."""
        return {'documents': [replace(doc, embedding=[float(len(doc.content)), 1.0, 2.0]) for doc in documents]}


def wait(client):
    """Aguarda o fim da indexação iniciada pela API de teste."""
    for _ in range(200):
        state = client.get('/index').json()
        if state['status'] != 'running':
            return state
        time.sleep(.05)
    raise AssertionError('Indexação não terminou')


def test_index_lifecycle(tmp_path, monkeypatch):
    """Verifica criação, reindexação, alterações de arquivos e preservação em falhas."""
    monkeypatch.setenv('RAGNAR_CONFIG', str(tmp_path / 'config.yaml'))
    monkeypatch.setenv('RAGNAR_INDEX', str(tmp_path / 'index'))
    monkeypatch.setattr('ragnar.indexing.OllamaDocumentEmbedder', FakeEmbedder)
    folder = tmp_path / 'docs'
    folder.mkdir()
    (folder / 'a.txt').write_text('primeira linha\nsegunda linha', encoding='utf-8')
    (folder / 'b.md').write_text('documento b', encoding='utf-8')
    (folder / 'ignored.md').write_text('ignorar', encoding='utf-8')
    with TestClient(app) as client:
        assert client.get('/index/collections').json() == []
        assert client.post('/index').status_code == 422
        config = client.get('/config').json()
        config.update(documents_path=str(folder), embedding_model='fake', exclusions=['ignored.md'], chunk_size=15, chunk_overlap=3)
        assert client.put('/config', json=config).status_code == 200
        assert client.post('/index').status_code == 202
        first = wait(client)
        assert first['status'] == 'succeeded', first
        assert first['result']['new'] == ['a.txt', 'b.md']
        assert not first['reindex_required']
        store = ChromaDocumentStore(collection_name=first['active_index'], persist_path=str(tmp_path / 'index' / 'chroma'))
        docs = store.filter_documents()
        assert {doc.meta['source'] for doc in docs} == {'a.txt', 'b.md'}
        assert any(doc.meta['start_line'] == 2 for doc in docs)
        (folder / 'a.txt').write_text('alterado', encoding='utf-8')
        (folder / 'b.md').unlink()
        (folder / 'c.txt').write_text('novo', encoding='utf-8')
        client.post('/index')
        second = wait(client)
        assert second['status'] == 'succeeded', second
        assert second['result'] == {'new': ['c.txt'], 'changed': ['a.txt'], 'removed': ['b.md']}
        assert first['active_index'] != second['active_index']
        old_name, active_name = first['active_index'], second['active_index']
        collections = client.get('/index/collections').json()
        assert [(item['name'], item['active'], item['file_count']) for item in collections] == [
            (active_name, True, 2), (old_name, False, 2),
        ]
        assert all(item['created_at'] for item in collections)
        old_url = f'/index/collections/{old_name}'
        assert client.get(f'{old_url}/files').json() == {'files': ['a.txt', 'b.md'], 'complete': True}
        assert client.get(f'/index/collections/{active_name}/files').json() == {
            'files': ['a.txt', 'c.txt'], 'complete': True,
        }
        assert client.delete(f'/index/collections/{active_name}').status_code == 409
        legacy_name = 'ragnar_' + 'a' * 32
        legacy = ChromaDocumentStore(collection_name=legacy_name, persist_path=str(tmp_path / 'index' / 'chroma'))
        legacy.write_documents(docs)
        assert client.get(f'/index/collections/{legacy_name}/files').json() == {
            'files': ['a.txt', 'b.md'], 'complete': False,
        }
        assert client.delete(old_url).status_code == 204
        assert client.get(f'{old_url}/files').status_code == 404
        assert client.delete(old_url).status_code == 404
        assert client.get('/index').json()['active_index'] == active_name
        config['embedding_model'] = 'outro'
        client.put('/config', json=config)
        assert client.get('/index').json()['reindex_required']
        config['documents_path'] = str(folder / 'inexistente')
        client.put('/config', json=config)
        client.post('/index')
        failed = wait(client)
        assert failed['status'] == 'failed'
        assert failed['active_index'] == second['active_index']


def test_empty_folder_is_valid(tmp_path, monkeypatch):
    """Verifica que uma pasta sem documentos produz um índice válido."""
    monkeypatch.setenv('RAGNAR_CONFIG', str(tmp_path / 'config.yaml'))
    monkeypatch.setenv('RAGNAR_INDEX', str(tmp_path / 'index'))
    with TestClient(app) as client:
        config = client.get('/config').json()
        config.update(documents_path=str(tmp_path), embedding_model='fake')
        client.put('/config', json=config)
        client.post('/index')
        assert wait(client)['status'] == 'succeeded'


def test_embedding_failure_preserves_active_index(tmp_path, monkeypatch):
    """Verifica que uma falha de embeddings preserva o índice ativo."""
    monkeypatch.setenv('RAGNAR_CONFIG', str(tmp_path / 'config.yaml'))
    monkeypatch.setenv('RAGNAR_INDEX', str(tmp_path / 'index'))
    monkeypatch.setattr('ragnar.indexing.OllamaDocumentEmbedder', FakeEmbedder)
    folder = tmp_path / 'docs'
    folder.mkdir()
    (folder / 'one.txt').write_text('conteúdo', encoding='utf-8')
    with TestClient(app) as client:
        config = client.get('/config').json()
        config.update(documents_path=str(folder), embedding_model='fake')
        client.put('/config', json=config)
        client.post('/index')
        old = wait(client)
        assert old['status'] == 'succeeded'
        class BrokenEmbedder(FakeEmbedder):
            """Simula uma falha na geração de embeddings."""
            def run(self, documents):
                """Busca uma execução persistida pelo identificador."""
                raise RuntimeError('falha simulada')
        monkeypatch.setattr('ragnar.indexing.OllamaDocumentEmbedder', BrokenEmbedder)
        client.post('/index')
        failed = wait(client)
        assert failed['status'] == 'failed'
        assert 'falha simulada' in failed['error']
        assert failed['active_index'] == old['active_index']


def test_concurrent_request_and_configuration_are_rejected(tmp_path, monkeypatch):
    """Verifica bloqueio de indexação e alteração de configuração concorrentes."""
    from threading import Event

    entered, release = Event(), Event()
    class BlockingEmbedder(FakeEmbedder):
        """Bloqueia a indexação para testar solicitações concorrentes."""
        def run(self, documents):
            """Busca uma execução persistida pelo identificador."""
            entered.set()
            assert release.wait(5)
            return super().run(documents)

    monkeypatch.setenv('RAGNAR_CONFIG', str(tmp_path / 'config.yaml'))
    monkeypatch.setenv('RAGNAR_INDEX', str(tmp_path / 'index'))
    monkeypatch.setattr('ragnar.indexing.OllamaDocumentEmbedder', BlockingEmbedder)
    folder = tmp_path / 'docs'
    folder.mkdir()
    (folder / 'a.txt').write_text('teste', encoding='utf-8')
    with TestClient(app) as client:
        config = client.get('/config').json()
        config.update(documents_path=str(folder), embedding_model='fake')
        client.put('/config', json=config)
        client.post('/index')
        try:
            assert entered.wait(5)
            assert client.post('/index').status_code == 409
            assert client.put('/config', json=config).status_code == 409
        finally:
            release.set()
        assert wait(client)['status'] == 'succeeded'
