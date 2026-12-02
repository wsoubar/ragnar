"""Testes dos comandos da CLI e do tratamento de falhas da API."""

import httpx
from typer.testing import CliRunner

from ragnar.cli import app

runner = CliRunner()


def test_commands_send_requests_and_print_json(monkeypatch):
    """Confere as rotas chamadas pelos comandos e a saída JSON."""
    calls = []
    def mock_request(method, url, **kwargs):
        """Simula uma resposta HTTP e registra a solicitação recebida."""
        calls.append((method, url, kwargs['json']))
        return httpx.Response(200, json={'mensagem': 'ação concluída'}, request=httpx.Request(method, url))
    monkeypatch.setattr('ragnar.cli.httpx.request', mock_request)
    monkeypatch.setenv('RAGNAR_API_URL', 'http://localhost:9999/')
    for args in [['estado'], ['configuracao'], ['indexar'], ['perguntar', 'Onde?'], ['avaliar'], ['avaliacoes']]:
        result = runner.invoke(app, args)
        assert result.exit_code == 0, result.output
        assert 'ação concluída' in result.output
    assert calls == [('GET', 'http://localhost:9999/index', None),
                     ('GET', 'http://localhost:9999/config', None),
                     ('POST', 'http://localhost:9999/index', None),
                     ('POST', 'http://localhost:9999/ask', {'question': 'Onde?'}),
                     ('POST', 'http://localhost:9999/evaluation/runs', None),
                     ('GET', 'http://localhost:9999/evaluation/runs', None)]


def test_errors_exit_nonzero(monkeypatch):
    """Confere mensagens e código de saída em erros de conexão e HTTP."""
    def fail(*args, **kwargs):
        """Simula uma falha de conexão com a API."""
        raise httpx.ConnectError('connection error')
    monkeypatch.setattr('ragnar.cli.httpx.request', fail)
    result = runner.invoke(app, ['estado'])
    assert result.exit_code == 1 and 'Não foi possível conectar' in result.output
    def reject(method, url, **kwargs):
        """Simula uma resposta de conflito da API."""
        return httpx.Response(409, json={'detail': 'Execute a reindexação.'}, request=httpx.Request(method, url))
    monkeypatch.setattr('ragnar.cli.httpx.request', reject)
    result = runner.invoke(app, ['perguntar', 'Algo?'])
    assert result.exit_code == 1 and 'Execute a reindexação.' in result.output


def test_cli_sends_configured_credentials(monkeypatch):
    """Verifica o envio da chave pela CLI sem exibi-la na saída."""
    def mock_request(method, url, **kwargs):
        assert kwargs['auth'] == ('ragnar', 'a' * 32)
        return httpx.Response(200, json={'status': 'ok'}, request=httpx.Request(method, url))
    monkeypatch.setattr('ragnar.cli.httpx.request', mock_request)
    monkeypatch.setenv('RAGNAR_API_KEY', 'a' * 32)
    result = runner.invoke(app, ['estado'])
    assert result.exit_code == 0
    assert 'a' * 32 not in result.output
