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
            return state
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


def test_hybrid_combines_semantic_and_keyword_rankings(tmp_path, monkeypatch):
    """A busca por palavras encontra uma fonte ausente do topo semântico sem reindexação."""
    from haystack import Document
    from ragnar.query import fuse_rankings, keyword_rank

    first = Document(id='a', content='Biblioteca fecha às dezoito horas')
    second = Document(id='b', content='Protocolo ZX900 em manutenção')
    assert [d.id for d in keyword_rank([first, second], 'protocolo zx900')] == ['b']
    assert keyword_rank([first, second], '!!!') == []
    assert {d.id for d, _ in fuse_rankings([first], [second], 2)} == {'a', 'b'}

    monkeypatch.setenv('RAGNAR_CONFIG', str(tmp_path / 'config.yaml'))
    monkeypatch.setenv('RAGNAR_INDEX', str(tmp_path / 'index'))
    monkeypatch.setattr('ragnar.indexing.OllamaDocumentEmbedder', DocumentEmbedder)
    monkeypatch.setattr('ragnar.query.OllamaTextEmbedder', TextEmbedder)
    folder = tmp_path / 'docs'
    folder.mkdir()
    (folder / 'a.txt').write_text('Biblioteca fecha às dezoito horas', encoding='utf-8')
    (folder / 'b.txt').write_text('Protocolo ZX900 em manutenção', encoding='utf-8')
    with TestClient(app) as client:
        config = client.get('/config').json()
        config.update(documents_path=str(folder), embedding_model='fake', top_k=2)
        client.put('/config', json=config)
        client.post('/index')
        wait_index(client)
        active = client.get('/index').json()['active_index']
        config['search_strategy'] = 'hybrid'
        assert client.put('/config', json=config).status_code == 200
        state = client.get('/index').json()
        assert not state['reindex_required'] and state['active_index'] == active
        response = client.post('/retrieve', json={'question': 'protocolo ZX900'})
        assert response.status_code == 200, response.text
        sources = response.json()['sources']
        assert {source['source'] for source in sources} == {'a.txt', 'b.txt'}
        assert sources[0]['source'] == 'b.txt'
        assert all(source['score'] > 0 for source in sources)


def test_pdf_retrieval_preserves_page_numbers(tmp_path, monkeypatch):
    """Exercita a extração real de um PDF com uma página vazia entre dois textos."""
    monkeypatch.setenv('RAGNAR_CONFIG', str(tmp_path / 'config.yaml'))
    monkeypatch.setenv('RAGNAR_INDEX', str(tmp_path / 'index'))
    monkeypatch.setenv('RAGNAR_EVALUATION', str(tmp_path / 'evaluation.sqlite3'))
    monkeypatch.setattr('ragnar.indexing.OllamaDocumentEmbedder', DocumentEmbedder)
    monkeypatch.setattr('ragnar.query.OllamaTextEmbedder', TextEmbedder)
    docs = tmp_path / 'docs'
    docs.mkdir()
    pdf = docs / 'manual.PDF'

    objects = [
        b'<< /Type /Catalog /Pages 2 0 R >>',
        b'<< /Type /Pages /Count 3 /Kids [4 0 R 6 0 R 8 0 R] >>',
        b'<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>',
    ]
    for content in (b'BT /F1 12 Tf 10 40 Td (Primeira pagina) Tj ET', b'',
                    b'BT /F1 12 Tf 10 40 Td (Terceira pagina) Tj ET'):
        stream_id = len(objects) + 2
        objects.append(
            b'<< /Type /Page /Parent 2 0 R /MediaBox [0 0 200 100]'
            b' /Resources << /Font << /F1 3 0 R >> >> /Contents %d 0 R >>' % stream_id
        )
        objects.append(b'<< /Length %d >>\nstream\n%s\nendstream' % (len(content), content))
    data = bytearray(b'%PDF-1.4\n')
    offsets = []
    for number, body in enumerate(objects, 1):
        offsets.append(len(data))
        data.extend(b'%d 0 obj\n%s\nendobj\n' % (number, body))
    start_xref = len(data)
    data.extend(b'xref\n0 %d\n0000000000 65535 f \n' % (len(objects) + 1))
    for offset in offsets:
        data.extend(b'%010d 00000 n \n' % offset)
    data.extend(b'trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n'
                % (len(objects) + 1, start_xref))
    pdf.write_bytes(data)

    with TestClient(app) as client:
        config = client.get('/config').json()
        config.update(documents_path=str(docs), embedding_model='fake')
        assert client.put('/config', json=config).status_code == 200
        assert client.post('/index').status_code == 202
        state = wait_index(client)
        assert state['result']['new'] == ['manual.PDF']
        result = client.post('/retrieve', json={'question': 'Quais páginas contêm texto?'})
        assert result.status_code == 200, result.text
        sources = result.json()['sources']
        assert {source['page']: source['content'].strip() for source in sources} == {
            1: 'Primeira pagina', 3: 'Terceira pagina',
        }
        assert all(source['source'] == 'manual.PDF' and 'start_line' not in source for source in sources)


def test_office_retrieval_with_locations(tmp_path, monkeypatch):
    """Indexa arquivos Office reais e verifica o texto e a localização retornados."""
    from docx import Document
    from openpyxl import Workbook

    monkeypatch.setenv('RAGNAR_CONFIG', str(tmp_path / 'config.yaml'))
    monkeypatch.setenv('RAGNAR_INDEX', str(tmp_path / 'index'))
    monkeypatch.setenv('RAGNAR_EVALUATION', str(tmp_path / 'evaluation.sqlite3'))
    monkeypatch.setattr('ragnar.indexing.OllamaDocumentEmbedder', DocumentEmbedder)
    monkeypatch.setattr('ragnar.query.OllamaTextEmbedder', TextEmbedder)
    docs = tmp_path / 'docs'
    docs.mkdir()

    document = Document()
    document.add_paragraph()
    document.add_paragraph('O atendimento começa às 9h.')
    table = document.add_table(rows=1, cols=2)
    table.rows[0].cells[0].text = 'Contato'
    table.rows[0].cells[1].text = 'Recepção'
    document.save(docs / 'guia.DOCX')

    workbook = Workbook()
    sheet = workbook.active
    sheet.title = 'Janeiro'
    sheet.append([None, 'Produto', 'Quantidade', 'Fórmula'])
    sheet.append([])
    sheet.append([None, 'Caderno', 0, '=C3+2'])
    workbook.create_sheet('Fevereiro')['A2'] = 'Resumo'
    workbook.save(docs / 'estoque.xlsx')
    workbook.close()

    with TestClient(app) as client:
        config = client.get('/config').json()
        config.update(documents_path=str(docs), embedding_model='fake', top_k=10)
        assert client.put('/config', json=config).status_code == 200
        assert client.post('/index').status_code == 202
        assert wait_index(client)['result']['new'] == ['estoque.xlsx', 'guia.DOCX']

        result = client.post('/retrieve', json={'question': 'O que consta na base?'})
        assert result.status_code == 200, result.text
        sources = result.json()['sources']
        paragraph = next(s for s in sources if s.get('paragraph') == 2)
        assert paragraph['content'] == 'O atendimento começa às 9h.'
        table_row = next(s for s in sources if s.get('table') == 1)
        assert table_row['row'] == 1 and table_row['content'] == 'Contato | Recepção'
        cells = next(s for s in sources if s.get('sheet') == 'Janeiro' and s['cell_range'] == 'B3:C3')
        assert cells['content'] == 'Produto (B3): Caderno | Quantidade (C3): 0'
        assert any(s.get('sheet') == 'Fevereiro' and s['cell_range'] == 'A2' for s in sources)
