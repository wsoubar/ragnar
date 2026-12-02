"""API HTTP da configuração e do estado do Ragnar."""

import os
from pathlib import Path
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request, status
from pydantic import BaseModel, ConfigDict, Field

from ragnar.config import Settings, SettingsStore
from ragnar.indexing import IndexManager
from ragnar.query import QueryConflict, QueryUnavailable, answer, retrieve
from ragnar.evaluation import EvaluationQuestion, EvaluationStore, Review, evaluate


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.store = SettingsStore(Path(os.environ.get("RAGNAR_CONFIG", "data/config.yaml")))
    app.state.store.read()
    app.state.index = IndexManager(Path(os.environ.get("RAGNAR_INDEX", "data/index")), app.state.store)
    app.state.evaluations = EvaluationStore(Path(os.environ.get("RAGNAR_EVALUATION", "data/evaluation.sqlite3")))
    yield


app = FastAPI(title="Ragnar", version="0.1.0", lifespan=lifespan)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/config", response_model=Settings)
def get_config(request: Request):
    return request.app.state.store.read()


@app.put("/config", response_model=Settings)
def put_config(settings: Settings, request: Request):
    try:
        request.app.state.index.update_config(settings)
    except RuntimeError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    return settings


@app.get("/index")
def index_status(request: Request):
    return request.app.state.index.status()


@app.post("/index", status_code=status.HTTP_202_ACCEPTED)
def index_start(request: Request):
    try:
        request.app.state.index.start()
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    return {"message": "Indexação iniciada. Consulte GET /index para acompanhar."}


class Question(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    question: str = Field(min_length=1, max_length=10000)


@app.post("/retrieve")
def retrieve_documents(body: Question, request: Request):
    try:
        _, sources = retrieve(request.app.state.index, body.question)
        return {"sources": sources}
    except QueryConflict as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except QueryUnavailable as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@app.post("/ask")
def ask_question(body: Question, request: Request):
    try:
        settings, sources = retrieve(request.app.state.index, body.question)
        return {"answer": answer(settings, body.question, sources), "sources": sources}
    except QueryConflict as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except QueryUnavailable as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@app.get('/evaluation/questions')
def evaluation_questions(request: Request):
    return request.app.state.evaluations.questions()


@app.post('/evaluation/questions', status_code=201)
def create_evaluation_question(body: EvaluationQuestion, request: Request):
    return request.app.state.evaluations.save_question(body)


@app.put('/evaluation/questions/{question_id}')
def update_evaluation_question(question_id: str, body: EvaluationQuestion, request: Request):
    try:
        return request.app.state.evaluations.save_question(body, question_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail='Pergunta não encontrada.') from exc


@app.delete('/evaluation/questions/{question_id}', status_code=204)
def delete_evaluation_question(question_id: str, request: Request):
    try:
        request.app.state.evaluations.delete_question(question_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail='Pergunta não encontrada.') from exc


@app.post('/evaluation/runs', status_code=201)
def run_evaluation(request: Request):
    try:
        return evaluate(request.app.state.evaluations, request.app.state.index)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except QueryConflict as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@app.get('/evaluation/runs')
def evaluation_runs(request: Request):
    return request.app.state.evaluations.runs()


@app.get('/evaluation/runs/{run_id}')
def evaluation_run(run_id: str, request: Request):
    try:
        return request.app.state.evaluations.run(run_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail='Execução não encontrada.') from exc


@app.post('/evaluation/runs/{run_id}/results/{question_id}/reviews', status_code=201)
def review_evaluation(run_id: str, question_id: str, body: Review, request: Request):
    try:
        return request.app.state.evaluations.review(run_id, question_id, body)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail='Execução ou resultado não encontrado.') from exc
