# Ragnar

## About Ragnar

Ragnar is a web application for asking natural-language questions about a document collection. The system indexes files, retrieves the most relevant passages for each question, and uses those passages as context to generate an answer. This approach is called RAG (*Retrieval-Augmented Generation*). The application also displays the files and locations of retrieved passages to make answers easier to check.

The project was developed to study and practice generative AI application engineering. Its goal is to explore the entire workflow, from text extraction and embedding creation to retrieval, generation, and answer evaluation. Ragnar makes it possible to compare semantic and hybrid search using the same set of questions, inspect retrieved passages, and record human reviews of answers.

Each instance works with one document collection. The repository includes a [fictional example collection](documentos-fontes/) with three TXT files for trying the workflow.

![Ragnar's Queries panel showing a question about Saturday, an answer of 9 a.m. to 1 p.m., and a passage retrieved from horarios.txt.](docs/imagens/ragnar-consulta.png)

## Quick start

To try the three fictional TXT files, use Python 3.11+, Node.js 26 with npm, and a running Ollama instance. From the repository root, prepare the environment and frontend:

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -e '.[dev]'
npm ci --prefix frontend
npm --prefix frontend run build
ollama pull embeddinggemma:latest
ollama pull qwen3.5:4b
.venv/bin/uvicorn ragnar.api:app --host 127.0.0.1 --port 8000
```

1. Open the [local dashboard](http://127.0.0.1:8000/). Under **Configuração**, set **Pasta de documentos** to `./documentos-fontes`, **Modelo de embeddings** to `embeddinggemma:latest`, and **Modelo de geração** to `qwen3.5:4b`. Save the configuration.
2. Under **Visão geral**, click **Iniciar indexação** and wait for processing to finish.
3. Under **Consultas**, ask **“Qual é o horário de atendimento aos sábados?”** and click **Gerar resposta**. The expected answer is **9 a.m. to 1 p.m.**, with `horarios.txt` among the sources.

The dashboard and example documents are in Portuguese. If you already use another collection, run the demonstration in a separate instance. Set `RAGNAR_CONFIG`, `RAGNAR_INDEX`, and `RAGNAR_EVALUATION` to separate paths and use a different port if your usual instance is running.

## Web dashboard

The web interface is Ragnar's operations dashboard. From a browser, you can:

- Configure the documents directory, Ollama models, and search strategy.
- Start indexing, monitor progress, and inspect index collections and files.
- Ask questions and inspect answers and retrieved passages.
- Create evaluation questions, run and compare evaluations, and record human reviews.

The CLI can also operate Ragnar from a terminal. Both the web interface and the CLI consume the same HTTP API.

## Architecture and technologies

| Part | Technology and responsibility |
| --- | --- |
| Web frontend | **TypeScript, React, and Vite**. The interface consumes the HTTP API. When the web build is available, FastAPI serves the frontend's static files. |
| API and CLI | **Python 3.11+, FastAPI, and Typer**. FastAPI exposes configuration, indexing, query, and evaluation operations, with interactive documentation via Swagger. The CLI, built with Typer, acts as an HTTP client. |
| RAG core | **Python, Haystack, and Ollama**. The core extracts text from TXT, Markdown, PDF, DOCX, and XLSX files, splits content into passages, and coordinates retrieval. Ollama runs the embedding and generation models configured for the instance. |
| Persistence | **Chroma, SQLite, and YAML**. Chroma stores the vector index. SQLite records evaluation questions, runs, and reviews. YAML stores the instance configuration. |
| Packaging and tests | **Docker, pytest, and Vitest**. Docker packages the API and frontend. Automated tests cover the backend and web interface. |

### How a question becomes an answer

1. **Indexing.** Ragnar extracts text from documents, splits it into passages, and generates embeddings, which are vector representations of text. The index associates each passage with its file and location.
2. **Retrieval.** When it receives a question, Ragnar searches for passages by semantic similarity. The hybrid strategy combines that search with lexical ranking using BM25.
3. **Generation.** Ragnar sends the question and retrieved passages to the language model. The API returns the answer and candidate sources. The passages help verify the answer, and correctness is assessed through human review.
4. **Evaluation.** During an evaluation run, the system records the configuration, questions, passages, and answers. The dashboard can compare two runs and inspect results for each question.

To follow the project's progress, see the [implementation plan](docs/plano-implementacao.md) and the records for phases [1](docs/andamento-fase-1.md), [2](docs/andamento-fase-2.md), [3](docs/andamento-fase-3.md), [4](docs/andamento-fase-4.md), and [5](docs/andamento-fase-5.md). These documents are in Portuguese.

## Run the API

Python 3.11 or later is required. Installation and tests for this stage were performed with Python 3.14.

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -e '.[dev]'
.venv/bin/uvicorn ragnar.api:app --host 127.0.0.1 --port 8000
```

Interactive documentation is available at `http://127.0.0.1:8000/docs`. The API provides `GET /health`, `GET /config`, and `PUT /config`; `PUT` accepts the complete configuration object. The YAML file is created at `data/config.yaml` on first startup. To change its location, set `RAGNAR_CONFIG` before starting the API.

`.venv` is a local environment ignored by Git. It can be recreated using the commands above; dependencies are defined in `pyproject.toml`.

No generation or embedding model is selected by default. Configure `documents_path` and `embedding_model` through `PUT /config` before indexing; to generate answers, also configure `generation_model`. Without `RAGNAR_API_KEY`, the API does not require authentication: keep it accessible locally only. For external access, see the [deployment guide](docs/implantacao.md). Run a single application process.

## CLI

With the API running, use the commands below. Responses are displayed as JSON; `indexar` starts the task and `estado` shows its progress.

```bash
.venv/bin/ragnar configuracao
.venv/bin/ragnar estado
.venv/bin/ragnar indexar
.venv/bin/ragnar perguntar 'Qual é o horário de funcionamento?'
```

For authenticated access, set `RAGNAR_API_KEY` in the CLI environment. The CLI uses `http://127.0.0.1:8000` by default; set `RAGNAR_API_URL` for another address. Configuration can be changed through the API or Swagger using the complete object returned by `GET /config`.

## Web interface

Node.js and npm are required. Development and the build were verified with Node.js 26. From the project root, install and run:

```bash
npm ci --prefix frontend
npm --prefix frontend run build
.venv/bin/uvicorn ragnar.api:app --host 127.0.0.1 --port 8000
```

Open `http://127.0.0.1:8000/`. FastAPI serves `frontend/dist` when the directory exists at startup; after creating the build for the first time, restart the API. The build is a local artifact ignored by Git; distributions must include that directory with the project. Swagger remains available at `/docs`. Container deployment is described in the [guide](docs/implantacao.md).

To develop the interface with automatic updates, keep the API running and execute `npm --prefix frontend run dev` in another terminal. Open `http://127.0.0.1:5173/`; Vite proxies API calls to `http://127.0.0.1:8000`. For a different API port, set `RAGNAR_API_PROXY` when starting Vite. Do not expose these development servers externally.

In the interface, import YAML or JSON to populate the form and review it before saving. The file must contain every field; only the save button changes the active configuration. Export uses the saved configuration. Evaluation waits for the API response, and the interface should remain open until it completes; an interruption of the API process prevents the run from being saved. Displayed sources are candidates, and coverage does not prove correctness. In **Avaliação**, select two runs to compare configurations, coverage, answers, and passages for each question.

## Limitations

- Each instance works with one document collection.
- Retrieved passages are candidate sources. Check them to verify whether they support the generated answer.
- With the hybrid strategy, lexical search scans the active collection's passages on each query. Cost grows with collection size.

## Technical guides

The following guides are in Portuguese:

- [Operations](docs/operacao.md) — indexing, collections, queries, and search strategies.
- [Evaluation](docs/avaliacao.md) — test questions, metrics, run comparison, and human review.
- [Deployment](docs/implantacao.md) — Docker Compose, persistence, authentication, Ollama, and HTTPS.
- [Swagger](http://127.0.0.1:8000/docs) — HTTP contracts when the local API is running.

## Tests

The Python suite includes a PDF extraction test that requires `pdftotext`.

```bash
.venv/bin/python -m pytest -q
npm --prefix frontend test
npm --prefix frontend run build
```

## Versioning and publishing

To publish a stable release, first update the version, review and test the changes, commit them, create a tag pointing to that commit, and push both. For example, for `0.1.3`, from the project root:

```bash
npm --prefix frontend version 0.1.3 --no-git-tag-version
git diff
.venv/bin/python -m pytest -q
npm --prefix frontend test
npm --prefix frontend run build
git add frontend/package.json frontend/package-lock.json pyproject.toml src/ragnar/api.py
git diff --cached
git commit -m "Release v0.1.3"
git tag -a v0.1.3 -m "Ragnar v0.1.3"
git push --atomic origin main refs/tags/v0.1.3
```

`npm version` also accepts `patch`, `minor`, or `major` and synchronizes the frontend, Python package, and API versions. The `--no-git-tag-version` option leaves the commit and tag for the following steps. Include any other necessary files in the commit after reviewing them. This example publishes the `main` branch; adjust the destination when working on another branch.

## License

Ragnar's code is available under the [MIT license](LICENSE). Dependencies and models retain their own licenses. See the [backend inventory](docs/licencas-dependencias.md), [frontend inventory](docs/licencas-frontend.md), and [Docker image inventory](docs/licencas-imagem.md). Also check the license of each model used with Ollama.
