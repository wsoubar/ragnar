# Ragnar

Aplicação RAG para uma base de documentos. A fase 1 está em andamento; consulte [o registro de execução](docs/andamento-fase-1.md) e [o plano](docs/plano-implementacao.md).

## Executar a API

Requer Python 3.11 ou superior. A instalação e os testes desta etapa foram feitos com Python 3.14.

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -e '.[dev]'
.venv/bin/uvicorn ragnar.api:app --host 127.0.0.1 --port 8000
```

A documentação interativa fica em `http://127.0.0.1:8000/docs`. A API oferece `GET /health`, `GET /config` e `PUT /config`; o `PUT` recebe o objeto completo de configuração. O YAML é criado em `data/config.yaml` na primeira inicialização. Para mudar o local, defina `RAGNAR_CONFIG` antes de iniciar a API.

Os modelos de geração e embeddings começam sem seleção e serão necessários para os fluxos RAG futuros. Ainda não há indexação, consultas ou CLI. A API não tem autenticação nesta etapa: mantenha-a acessível apenas localmente.

## Testes

```bash
.venv/bin/python -m pytest -q
```
