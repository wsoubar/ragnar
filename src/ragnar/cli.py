"""Cliente de linha de comando para a API do Ragnar."""

import json
import os

import httpx
import typer

app = typer.Typer(no_args_is_help=True, help="Cliente da API do Ragnar.")


def request(method, path, body=None):
    """Envia uma solicitação à API e apresenta o resultado ou um erro na CLI."""
    base_url = os.environ.get('RAGNAR_API_URL', 'http://127.0.0.1:8000').rstrip('/')
    try:
        key = os.environ.get('RAGNAR_API_KEY')
        response = httpx.request(method, base_url + path, json=body, timeout=180.0, auth=('ragnar', key) if key else None)
        response.raise_for_status()
        typer.echo(json.dumps(response.json(), ensure_ascii=False, indent=2))
    except httpx.HTTPStatusError as exc:
        try:
            detail = exc.response.json().get('detail', 'Erro retornado pela API.')
        except ValueError:
            detail = 'Erro retornado pela API.'
        typer.echo(f'Erro HTTP {exc.response.status_code}: {detail}', err=True)
        raise typer.Exit(code=1) from exc
    except httpx.RequestError as exc:
        typer.echo('Não foi possível conectar à API. Verifique RAGNAR_API_URL e se o serviço está ativo.', err=True)
        raise typer.Exit(code=1) from exc
    except ValueError as exc:
        typer.echo('A API retornou uma resposta inválida.', err=True)
        raise typer.Exit(code=1) from exc


@app.command('estado')
def estado():
    """Consulta o estado da indexação."""
    request('GET', '/index')


@app.command('configuracao')
def configuracao():
    """Consulta a configuração ativa."""
    request('GET', '/config')


@app.command('indexar')
def indexar():
    """Inicia a indexação em segundo plano."""
    request('POST', '/index')


@app.command('perguntar')
def perguntar(pergunta: str = typer.Argument(help='Pergunta para a base de documentos.')):
    """Faz uma pergunta e apresenta a resposta e as fontes."""
    request('POST', '/ask', {'question': pergunta})


@app.command('avaliar')
def avaliar():
    """Executa a avaliação cadastrada na API."""
    request('POST', '/evaluation/runs')


@app.command('avaliacoes')
def avaliacoes():
    """Lista as avaliações registradas."""
    request('GET', '/evaluation/runs')


if __name__ == '__main__':
    app()
