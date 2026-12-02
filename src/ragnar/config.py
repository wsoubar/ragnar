"""Configuração validada e persistida do Ragnar."""

import os
import tempfile
from pathlib import Path
from threading import RLock
from typing import Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, HttpUrl, model_validator


class Settings(BaseModel):
    """Define os campos, valores padrão e limites da configuração da instância."""
    model_config = ConfigDict(extra="forbid")

    documents_path: str = Field(default="./documents", min_length=1)
    exclusions: list[str] = Field(default_factory=list)
    ollama_url: HttpUrl = HttpUrl("http://localhost:11434")
    generation_model: str = ""
    embedding_model: str = ""
    chunk_size: int = Field(default=500, ge=1)
    chunk_overlap: int = Field(default=50, ge=0)
    search_strategy: Literal["semantic", "hybrid"] = "semantic"
    top_k: int = Field(default=5, ge=1, le=100)
    generation_instructions: str = "Responda com base nos documentos e informe quando não houver evidência suficiente."

    @model_validator(mode="after")
    def validate_overlap(self):
        """Valida a sobreposição dos trechos e impede credenciais na URL do Ollama."""
        if self.chunk_overlap >= self.chunk_size:
            raise ValueError("A sobreposição deve ser menor que o tamanho do trecho.")
        if self.ollama_url.username or self.ollama_url.password:
            raise ValueError("O endereço do Ollama não deve conter credenciais.")
        return self


class SettingsStore:
    """Lê e grava a configuração YAML com acesso sincronizado."""
    def __init__(self, path: Path):
        self.path = path
        self._lock = RLock()

    def read(self) -> Settings:
        """Carrega a configuração validada ou cria o arquivo com os valores padrão."""
        with self._lock:
            if not self.path.exists():
                settings = Settings()
                self.write(settings)
                return settings
            with self.path.open(encoding="utf-8") as stream:
                data = yaml.safe_load(stream)
            if not isinstance(data, dict):
                raise ValueError("A configuração YAML deve conter um objeto.")
            return Settings.model_validate(data)

    def write(self, settings: Settings) -> None:
        """Persiste a configuração por substituição atômica do arquivo."""
        with self._lock:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            # O arquivo temporário fica no mesmo diretório para permitir a troca atômica.
            with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=self.path.parent, delete=False) as stream:
                temporary = Path(stream.name)
                yaml.safe_dump(settings.model_dump(mode="json"), stream, allow_unicode=True, sort_keys=False)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temporary, self.path)
