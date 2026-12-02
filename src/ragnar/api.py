"""API HTTP da configuração e do estado do Ragnar."""

import os
from pathlib import Path
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request

from ragnar.config import Settings, SettingsStore


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.store = SettingsStore(Path(os.environ.get("RAGNAR_CONFIG", "data/config.yaml")))
    app.state.store.read()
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
    request.app.state.store.write(settings)
    return settings
