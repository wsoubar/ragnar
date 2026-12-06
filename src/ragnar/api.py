"""API HTTP da configuração e do estado do Ragnar."""

import os
import json
import base64
import binascii
import hmac
from pathlib import Path
from contextlib import asynccontextmanager
from typing import Literal
from urllib.parse import urlsplit

import yaml
from chromadb.errors import NotFoundError
from fastapi import FastAPI, HTTPException, Request, status
from fastapi.responses import Response, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field
from pydantic import ValidationError

from ragnar.config import Settings, SettingsStore
from ragnar.indexing import IndexManager
from ragnar.query import QueryConflict, QueryUnavailable, answer, retrieve
from ragnar.evaluation import EvaluationQuestion, EvaluationStore, Review, evaluate


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Inicializa os armazenamentos compartilhados durante o ciclo de vida da API."""
    key = os.environ.get('RAGNAR_API_KEY', '')
    if (key and (len(key) < 32 or not key.isascii() or not all(c.isalnum() or c in '-_' for c in key))) or (not key and os.environ.get('RAGNAR_REQUIRE_API_KEY') == '1'):
        raise RuntimeError('RAGNAR_API_KEY deve conter ao menos 32 caracteres ASCII, usando letras, números, hífen ou sublinhado.')
    app.state.api_key = key
    app.state.store = SettingsStore(Path(os.environ.get("RAGNAR_CONFIG", "data/config.yaml")))
    app.state.store.read()
    app.state.index = IndexManager(Path(os.environ.get("RAGNAR_INDEX", "data/index")), app.state.store)
    app.state.evaluations = EvaluationStore(Path(os.environ.get("RAGNAR_EVALUATION", "data/evaluation.sqlite3")))
    yield


app = FastAPI(title="Ragnar", version="0.1.0", lifespan=lifespan)


@app.middleware('http')
async def protect_instance(request: Request, call_next):
    """Protege também a interface e bloqueia alterações originadas de outros sites."""
    key = request.app.state.api_key
    if key:
        authorization = request.headers.get('authorization', '')
        valid = False
        try:
            scheme, encoded = authorization.split(' ', 1)
            decoded = base64.b64decode(encoded, validate=True).decode('ascii')
            username, password = decoded.split(':', 1)
            valid = scheme.lower() == 'basic' and hmac.compare_digest(username, 'ragnar') and hmac.compare_digest(password, key)
        except (ValueError, UnicodeError, binascii.Error):
            pass
        if not valid:
            return JSONResponse({'detail': 'Autenticação necessária.'}, status_code=401, headers={'WWW-Authenticate': 'Basic realm="Ragnar", charset="UTF-8"', 'Cache-Control': 'no-store'})
        origin = request.headers.get('origin')
        if origin and request.method not in ('GET', 'HEAD', 'OPTIONS'):
            parsed = urlsplit(origin)
            if parsed.scheme not in ('http', 'https') or parsed.netloc.lower() != request.headers.get('host', '').lower():
                return JSONResponse({'detail': 'Origem não permitida.'}, status_code=403)
    response = await call_next(request)
    if key:
        response.headers['Cache-Control'] = 'no-store'
    return response


@app.get("/health")
def health():
    """Informa que a API está respondendo."""
    return {"status": "ok"}


@app.get("/config", response_model=Settings)
def get_config(request: Request):
    """Retorna a configuração persistida da instância."""
    return request.app.state.store.read()


@app.put("/config", response_model=Settings)
def put_config(settings: Settings, request: Request):
    """Atualiza a configuração validada, respeitando a trava de indexação."""
    try:
        request.app.state.index.update_config(settings)
    except RuntimeError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    return settings


class ConfigurationFile(BaseModel):
    """Representa o conteúdo e formato de um arquivo de configuração importado."""
    model_config = ConfigDict(extra='forbid')
    content: str = Field(max_length=100_000)
    format: Literal['json', 'yaml']


@app.post('/config/parse', response_model=Settings)
def parse_config(body: ConfigurationFile):
    """Valida um arquivo completo de configuração sem aplicá-lo."""
    try:
        data = json.loads(body.content) if body.format == 'json' else yaml.safe_load(body.content)
        if not isinstance(data, dict) or set(data) != set(Settings.model_fields):
            raise ValueError('O arquivo deve conter todos os campos de configuração, sem campos adicionais.')
        return Settings.model_validate(data)
    except (ValueError, yaml.YAMLError, ValidationError) as exc:
        raise HTTPException(status_code=422, detail='Arquivo de configuração inválido ou incompleto.') from exc


@app.get('/config/export/{file_format}')
def export_config(file_format: Literal['json', 'yaml'], request: Request):
    """Disponibiliza a configuração atual para download em JSON ou YAML."""
    data = request.app.state.store.read().model_dump(mode='json')
    if file_format == 'json':
        content = json.dumps(data, ensure_ascii=False, indent=2)
        media_type = 'application/json'
    else:
        content = yaml.safe_dump(data, allow_unicode=True, sort_keys=False)
        media_type = 'application/yaml'
    return Response(content=content, media_type=media_type,
                    headers={'Content-Disposition': f'attachment; filename="ragnar-config.{file_format}"'})


@app.get("/index")
def index_status(request: Request):
    """Retorna o estado atual da indexação."""
    return request.app.state.index.status()


@app.post("/index", status_code=status.HTTP_202_ACCEPTED)
def index_start(request: Request):
    """Solicita a indexação assíncrona da base de documentos."""
    try:
        request.app.state.index.start()
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    return {"message": "Indexação iniciada. Consulte GET /index para acompanhar."}


@app.get('/index/collections')
def index_collections(request: Request):
    """Lista as coleções persistidas no índice."""
    return request.app.state.index.collections()


@app.get('/index/collections/{name}/files')
def index_collection_files(name: str, request: Request):
    """Lista os arquivos presentes na coleção selecionada."""
    try:
        return request.app.state.index.collection_files(name)
    except NotFoundError as exc:
        raise HTTPException(status_code=404, detail='Coleção não encontrada.') from exc


@app.delete('/index/collections/{name}', status_code=204)
def index_delete_collection(name: str, request: Request):
    """Remove uma coleção inativa do Chroma."""
    try:
        request.app.state.index.delete_collection(name)
    except NotFoundError as exc:
        raise HTTPException(status_code=404, detail='Coleção não encontrada.') from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


class Question(BaseModel):
    """Valida o texto de uma pergunta enviada à API."""
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    question: str = Field(min_length=1, max_length=10000)


@app.post("/retrieve")
def retrieve_documents(body: Question, request: Request):
    """Retorna fontes para uma pergunta sem gerar uma resposta."""
    try:
        _, sources = retrieve(request.app.state.index, body.question)
        return {"sources": sources}
    except QueryConflict as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except QueryUnavailable as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@app.post("/ask")
def ask_question(body: Question, request: Request):
    """Recupera fontes e gera uma resposta para a pergunta."""
    try:
        settings, sources = retrieve(request.app.state.index, body.question)
        return {"answer": answer(settings, body.question, sources), "sources": sources}
    except QueryConflict as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except QueryUnavailable as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@app.get('/evaluation/questions')
def evaluation_questions(request: Request):
    """Lista as perguntas cadastradas para avaliação."""
    return request.app.state.evaluations.questions()


@app.post('/evaluation/questions', status_code=201)
def create_evaluation_question(body: EvaluationQuestion, request: Request):
    """Cadastra uma pergunta de avaliação."""
    return request.app.state.evaluations.save_question(body)


@app.put('/evaluation/questions/{question_id}')
def update_evaluation_question(question_id: str, body: EvaluationQuestion, request: Request):
    """Atualiza uma pergunta de avaliação existente."""
    try:
        return request.app.state.evaluations.save_question(body, question_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail='Pergunta não encontrada.') from exc


@app.delete('/evaluation/questions/{question_id}', status_code=204)
def delete_evaluation_question(question_id: str, request: Request):
    """Exclui uma pergunta do conjunto de avaliação."""
    try:
        request.app.state.evaluations.delete_question(question_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail='Pergunta não encontrada.') from exc


@app.post('/evaluation/runs', status_code=201)
def run_evaluation(request: Request):
    """Executa o conjunto de avaliação sobre o índice ativo."""
    try:
        return evaluate(request.app.state.evaluations, request.app.state.index)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except QueryConflict as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@app.get('/evaluation/runs')
def evaluation_runs(request: Request):
    """Lista o histórico de execuções de avaliação."""
    return request.app.state.evaluations.runs()


@app.get('/evaluation/runs/{run_id}')
def evaluation_run(run_id: str, request: Request):
    """Retorna uma execução de avaliação pelo identificador."""
    try:
        return request.app.state.evaluations.run(run_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail='Execução não encontrada.') from exc


@app.post('/evaluation/runs/{run_id}/results/{question_id}/reviews', status_code=201)
def review_evaluation(run_id: str, question_id: str, body: Review, request: Request):
    """Registra uma revisão humana de um resultado."""
    try:
        return request.app.state.evaluations.review(run_id, question_id, body)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail='Execução ou resultado não encontrado.') from exc


# O build é opcional durante o desenvolvimento da API.
frontend_dist = Path(os.environ.get('RAGNAR_FRONTEND_DIST', str(Path(__file__).resolve().parents[2] / 'frontend' / 'dist')))
if frontend_dist.is_dir():
    app.mount('/', StaticFiles(directory=frontend_dist, html=True), name='frontend')
