import httpx
from typer.testing import CliRunner

from ragnar.cli import app

runner = CliRunner()


def test_commands_send_requests_and_print_json(monkeypatch):
    calls = []
    def mock_request(method, url, **kwargs):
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
    def fail(*args, **kwargs):
        raise httpx.ConnectError('connection error')
    monkeypatch.setattr('ragnar.cli.httpx.request', fail)
    result = runner.invoke(app, ['estado'])
    assert result.exit_code == 1 and 'Não foi possível conectar' in result.output
    def reject(method, url, **kwargs):
        return httpx.Response(409, json={'detail': 'Execute a reindexação.'}, request=httpx.Request(method, url))
    monkeypatch.setattr('ragnar.cli.httpx.request', reject)
    result = runner.invoke(app, ['perguntar', 'Algo?'])
    assert result.exit_code == 1 and 'Execute a reindexação.' in result.output
