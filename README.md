# Ragnar

## Sobre o Ragnar

O Ragnar é uma aplicação web para fazer perguntas em linguagem natural sobre uma base de documentos. O sistema indexa os arquivos, recupera os trechos mais relevantes para cada pergunta e usa esses trechos como contexto para gerar uma resposta. Essa abordagem é chamada de RAG (*Retrieval-Augmented Generation*). A aplicação também mostra os arquivos e as localizações dos trechos recuperados para facilitar a conferência da resposta.

O projeto foi desenvolvido para estudar e praticar engenharia de aplicações com IA generativa. O objetivo é experimentar o fluxo completo, da extração de texto e da criação de embeddings até a recuperação, a geração e a avaliação de respostas. O Ragnar permite comparar busca semântica e híbrida usando o mesmo conjunto de perguntas, inspecionar os trechos recuperados e registrar a revisão humana das respostas.

Cada instância trabalha com uma base de documentos. O repositório inclui uma [base fictícia de exemplo](documentos-fontes/) para experimentar o fluxo com três arquivos TXT.

![Painel Consultas do Ragnar com a pergunta sobre sábado, a resposta das 9h às 13h e o trecho recuperado de horarios.txt.](docs/imagens/ragnar-consulta.png)

## Início rápido

Para experimentar com os três TXT fictícios, use Python 3.11+, Node.js 26 com npm e o Ollama em execução. Na raiz do repositório, prepare o ambiente e o frontend:

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -e '.[dev]'
npm ci --prefix frontend
npm --prefix frontend run build
ollama pull embeddinggemma:latest
ollama pull qwen3.5:4b
.venv/bin/uvicorn ragnar.api:app --host 127.0.0.1 --port 8000
```

1. Abra [o painel local](http://127.0.0.1:8000/). Em **Configuração**, defina **Pasta de documentos** como `./documentos-fontes`, **Modelo de embeddings** como `embeddinggemma:latest` e **Modelo de geração** como `qwen3.5:4b`. Salve a configuração.
2. Em **Visão geral**, clique em **Iniciar indexação** e aguarde o fim do processamento.
3. Em **Consultas**, pergunte **“Qual é o horário de atendimento aos sábados?”** e clique em **Gerar resposta**. A resposta esperada é **das 9h às 13h**, com `horarios.txt` entre as fontes.

Se já usa outra base, execute a demonstração em uma instância separada. Defina `RAGNAR_CONFIG`, `RAGNAR_INDEX` e `RAGNAR_EVALUATION` com caminhos próprios e use outra porta se a instância habitual estiver ativa.

## Painel web

A interface web é o painel de operação do Ragnar. Pelo navegador, é possível:

- Configurar a pasta de documentos, os modelos do Ollama e a estratégia de busca.
- Iniciar a indexação, acompanhar seu andamento e consultar as coleções e os arquivos do índice.
- Fazer perguntas e inspecionar a resposta e os trechos recuperados.
- Cadastrar perguntas de avaliação, executar e comparar avaliações e registrar revisões humanas.

A CLI também permite operar o Ragnar pelo terminal. A interface web e a CLI consomem a mesma API HTTP.

## Arquitetura e tecnologias

| Parte | Tecnologia e responsabilidade |
| --- | --- |
| Frontend web | **TypeScript, React e Vite**. A interface consome a API HTTP. Quando o build web está disponível, o próprio FastAPI serve os arquivos estáticos do frontend. |
| API e CLI | **Python 3.11+, FastAPI e Typer**. O FastAPI expõe as operações de configuração, indexação, consulta e avaliação, com documentação interativa via Swagger. A CLI, construída com Typer, funciona como cliente HTTP. |
| Núcleo RAG | **Python, Haystack e Ollama**. O núcleo extrai texto de TXT, Markdown, PDF, DOCX e XLSX, divide o conteúdo em trechos e coordena a recuperação. O Ollama executa os modelos de embeddings e de geração configurados para a instância. |
| Persistência | **Chroma, SQLite e YAML**. O Chroma armazena o índice vetorial. O SQLite registra perguntas, execuções e revisões de avaliação. O YAML guarda a configuração da instância. |
| Empacotamento e testes | **Docker, pytest e Vitest**. O Docker empacota a API e o frontend. Os testes automatizados cobrem o backend e a interface web. |

### Como uma pergunta vira resposta

1. **Indexação.** O Ragnar extrai o texto dos documentos, divide o conteúdo em trechos e gera embeddings, que são representações vetoriais do texto. O índice associa cada trecho ao arquivo e à sua localização.
2. **Recuperação.** Ao receber uma pergunta, o Ragnar busca trechos por similaridade semântica. Na estratégia híbrida, combina essa busca com a classificação lexical por termos usando BM25.
3. **Geração.** O Ragnar envia a pergunta e os trechos recuperados ao modelo de linguagem. A API devolve a resposta e as fontes candidatas. Os trechos permitem conferir a resposta, e a correção é julgada na revisão humana.
4. **Avaliação.** Em uma execução de avaliação, o sistema registra a configuração, as perguntas, os trechos e as respostas. O painel permite comparar duas execuções e examinar os resultados por pergunta.

Para acompanhar a evolução do projeto, consulte o [plano de implementação](docs/plano-implementacao.md) e os registros das fases [1](docs/andamento-fase-1.md), [2](docs/andamento-fase-2.md), [3](docs/andamento-fase-3.md), [4](docs/andamento-fase-4.md) e [5](docs/andamento-fase-5.md).

## Executar a API

Requer Python 3.11 ou superior. A instalação e os testes desta etapa foram feitos com Python 3.14.

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -e '.[dev]'
.venv/bin/uvicorn ragnar.api:app --host 127.0.0.1 --port 8000
```

A documentação interativa fica em `http://127.0.0.1:8000/docs`. A API oferece `GET /health`, `GET /config` e `PUT /config`; o `PUT` recebe o objeto completo de configuração. O YAML é criado em `data/config.yaml` na primeira inicialização. Para mudar o local, defina `RAGNAR_CONFIG` antes de iniciar a API.

O `.venv` é um ambiente local, ignorado pelo Git. Pode ser recriado com os comandos acima; as dependências são definidas em `pyproject.toml`.

Os modelos de geração e embeddings começam sem seleção. Configure `documents_path` e `embedding_model` pelo `PUT /config` antes de indexar; para gerar respostas, configure também `generation_model`. Sem `RAGNAR_API_KEY`, a API não exige autenticação: mantenha-a acessível apenas localmente. Para acesso externo, consulte o [guia de implantação](docs/implantacao.md). Use um único processo da aplicação.

## CLI

Com a API em execução, use os comandos abaixo. As respostas são exibidas em JSON; `indexar` inicia a tarefa e `estado` mostra seu progresso.

```bash
.venv/bin/ragnar configuracao
.venv/bin/ragnar estado
.venv/bin/ragnar indexar
.venv/bin/ragnar perguntar 'Qual é o horário de funcionamento?'
```

Para acesso autenticado, defina `RAGNAR_API_KEY` no ambiente da CLI. A CLI usa `http://127.0.0.1:8000` por padrão; defina `RAGNAR_API_URL` para outro endereço. A configuração pode ser alterada pela API ou pelo Swagger, usando o objeto completo retornado por `GET /config`.

## Interface web

Requer Node.js e npm. O desenvolvimento e o build foram verificados com Node.js 26. Na raiz do projeto, instale e execute:

```bash
npm ci --prefix frontend
npm --prefix frontend run build
.venv/bin/uvicorn ragnar.api:app --host 127.0.0.1 --port 8000
```

Acesse `http://127.0.0.1:8000/`. O FastAPI serve `frontend/dist` quando o diretório existe ao iniciar; após gerar o build pela primeira vez, reinicie a API. O build é um artefato local ignorado pelo Git; a distribuição deve incluir esse diretório junto ao projeto. Swagger continua em `/docs`. A implantação em container está descrita no [guia](docs/implantacao.md).

Para desenvolver a interface com atualização automática, mantenha a API em execução e, em outro terminal, execute `npm --prefix frontend run dev`. Acesse `http://127.0.0.1:5173/`; o Vite encaminha chamadas à API em `http://127.0.0.1:8000`. Para outra porta da API, defina `RAGNAR_API_PROXY` ao iniciar o Vite. Não exponha esses servidores de desenvolvimento externamente.

Na interface, importe YAML ou JSON para preencher o formulário e revise-o antes de salvar. O arquivo precisa conter todos os campos; só o botão de salvar altera a configuração ativa. A exportação usa a configuração já salva. A avaliação aguarda a resposta da API, e deve permanecer aberta até terminar; uma interrupção no processo da API não salva a execução. As fontes exibidas são candidatas e a cobertura não comprova correção. Em Avaliação, selecione duas execuções para comparar configurações, cobertura, respostas e trechos por pergunta.

## Limitações

- Cada instância trabalha com uma base de documentos.
- Os trechos recuperados são fontes candidatas. Confira-os para verificar se sustentam a resposta gerada.
- Na estratégia híbrida, a busca lexical percorre os trechos da coleção ativa a cada consulta. O custo cresce com o tamanho da coleção.

## Guias técnicos

- [Operação](docs/operacao.md) — indexação, coleções, consultas e estratégias de busca.
- [Avaliação](docs/avaliacao.md) — perguntas de teste, métricas, comparação de execuções e revisão humana.
- [Implantação](docs/implantacao.md) — Docker Compose, persistência, autenticação, Ollama e HTTPS.
- [Swagger](http://127.0.0.1:8000/docs) — contratos HTTP com a API local em execução.

## Testes

A suíte Python inclui um teste de extração de PDF que requer `pdftotext`.

```bash
.venv/bin/python -m pytest -q
npm --prefix frontend test
npm --prefix frontend run build
```

## Versionamento e publicação

Para publicar uma versão estável, atualize primeiro a versão, revise e teste, faça o commit, crie a tag apontando para esse commit e envie ambos. Por exemplo, para `0.1.3`, na raiz do projeto:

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

O `npm version` também aceita `patch`, `minor` ou `major` e sincroniza a versão do frontend, do pacote Python e da API. A opção `--no-git-tag-version` deixa o commit e a tag para as etapas seguintes. Inclua outros arquivos necessários no commit após revisar seu conteúdo. O exemplo publica a branch `main`; ajuste o destino se estiver trabalhando em outra branch.

## Licença

O código do Ragnar é disponibilizado sob a [licença MIT](LICENSE). As dependências e os modelos mantêm suas próprias licenças. Consulte o [inventário do backend](docs/licencas-dependencias.md), o [inventário do frontend](docs/licencas-frontend.md) e o [inventário da imagem Docker](docs/licencas-imagem.md). Confira também a licença de cada modelo usado no Ollama.
