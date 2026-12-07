# Ragnar

## Sobre o Ragnar

O Ragnar é uma aplicação web para fazer perguntas em linguagem natural sobre uma base de documentos. O sistema indexa os arquivos, recupera os trechos mais relevantes para cada pergunta e usa esses trechos como contexto para gerar uma resposta. Essa abordagem é chamada de RAG (*Retrieval-Augmented Generation*). A aplicação também mostra os arquivos e as localizações dos trechos recuperados para facilitar a conferência da resposta.

O projeto foi desenvolvido para estudar e praticar engenharia de aplicações com IA generativa. O objetivo é experimentar o fluxo completo, da extração de texto e da criação de embeddings até a recuperação, a geração e a avaliação de respostas. O Ragnar permite comparar busca semântica e híbrida usando o mesmo conjunto de perguntas, inspecionar os trechos recuperados e registrar a revisão humana das respostas.

Cada instância trabalha com uma base de documentos. O repositório inclui uma [base fictícia de exemplo](documentos-fontes/) para experimentar o fluxo com três arquivos TXT.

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

## Indexação

- `POST /index` inicia a indexação em segundo plano; `GET /index` informa estado, progresso em trechos, erros, arquivos novos, alterados e removidos e se a configuração exige reindexação.
- Na tela **Visão geral**, **Atualizar estado** consulta o andamento da indexação. Use **Iniciar indexação** para ler novamente a pasta de documentos e criar uma coleção.
- Arquivos `.txt` e `.md` UTF-8, PDFs com texto extraível, documentos `.docx` e planilhas `.xlsx` são processados recursivamente. Exclusões aceitam padrões glob correspondentes ao caminho relativo ou nome. Links simbólicos são ignorados. Tamanho e sobreposição dos trechos são medidos em caracteres. Os metadados registram a origem e a localização do trecho conforme o formato.
- Para indexar PDFs localmente, instale o pacote `poppler-utils` (comando `pdftotext`). A imagem Docker já inclui o pacote. Páginas sem texto são ignoradas e PDFs digitalizados precisam passar por OCR antes da indexação. PDFs que falham na extração interrompem a indexação e preservam o índice ativo.
- No Word, são indexados os parágrafos e as tabelas do corpo principal. As fontes indicam o número do parágrafo ou da tabela e da linha. No Excel, cada aba é lida por linha. A primeira linha preenchida fornece os rótulos das colunas. As fontes indicam a aba e o intervalo de células. Fórmulas entram pelos resultados salvos no arquivo. Células de fórmula sem resultado salvo são omitidas. Para incluir arquivos Office ou PDFs em uma base existente, execute a indexação novamente.
- Para indexar uma planilha `.xlsb` ou `.xls`, salve uma cópia como `.xlsx` no Excel. Para documentos `.doc`, salve uma cópia como `.docx`. Coloque a cópia na pasta configurada e execute a indexação.
- O Chroma persiste o banco `chroma.sqlite3` e os arquivos dos índices vetoriais em `data/index/chroma/`. O arquivo `data/index/manifest.json` identifica a coleção ativa. Se você definir `RAGNAR_INDEX`, os caminhos passam a ser `<RAGNAR_INDEX>/chroma/` e `<RAGNAR_INDEX>/manifest.json`.
- A pasta de documentos deve existir e o modelo de embeddings deve estar instalado no Ollama configurado.
- Cada execução reconstrói todos os embeddings em uma nova coleção; o índice anterior permanece ativo se ocorrer erro. Coleções anteriores são preservadas e consomem espaço até serem removidas. A detecção de incompatibilidade usa a configuração, não detecta alterações no conteúdo de um modelo mantido sob o mesmo nome; nesse caso, reindexe manualmente.
- A tarefa roda no processo da API. Se ele for interrompido, execute a indexação novamente. O controle de concorrência é local ao processo; não inicie múltiplos workers ou instâncias sobre os mesmos arquivos.

## Coleções do índice

Na tela **Visão geral**, a seção **Coleções do índice** mostra o nome, a data e a quantidade de arquivos disponível. A coleção ativa aparece primeiro. As inativas com data aparecem da mais recente para a mais antiga.

1. Clique no nome de uma coleção para conferir os arquivos associados a ela. As consultas usam a coleção da última indexação bem-sucedida.
2. Para excluir uma coleção inativa, clique em **Remover coleção** e depois em **Confirmar remoção**. A operação é permanente no Chroma e preserva os arquivos originais e o histórico de avaliação. A API bloqueia a remoção da coleção ativa, de coleções em uso e durante a indexação.

Novas coleções guardam a data de criação em UTC no metadado `ragnar_created_at`. A interface mostra a data no horário local do navegador. Coleções antigas sem esse metadado exibem **Indisponível**. Quando o catálogo original também estiver ausente, os arquivos são identificados pelos trechos existentes. Essa lista pode omitir arquivos que não geraram trechos.

Os endpoints são `GET /index/collections`, `GET /index/collections/{name}/files` e `DELETE /index/collections/{name}`. Consulte `/docs` para os contratos.

## Consultas

Com a indexação concluída, use `POST /retrieve` para recuperar trechos ou `POST /ask` para gerar uma resposta. Ambos recebem, por exemplo, `{"question": "Qual é o horário de funcionamento?"}`. A resposta inclui o arquivo de origem e a localização de cada trecho. Use `start_line` para TXT e Markdown, `page` para PDF, `paragraph` ou `table` e `row` para DOCX, e `sheet` e `cell_range` para XLSX. Os deslocamentos são relativos ao texto extraído da seção de origem. As fontes são trechos candidatos fornecidos ao modelo. O modelo é orientado a citar fontes como `[1]`.

Se o índice não existir ou a configuração for incompatível, a API retorna `409`; falhas na recuperação ou no Ollama retornam `502`. Um índice vazio resulta em resposta de evidência insuficiente. A busca semântica retorna os trechos mais próximos mesmo para perguntas sem resposta; não há limiar de relevância. A estratégia `hybrid` combina a busca semântica com BM25 por palavras sobre os trechos da coleção ativa, usando Reciprocal Rank Fusion (RRF, constante 60). A consulta considera até três vezes `top_k` candidatos de cada lista, limitados ao tamanho da coleção, e retorna até `top_k` trechos. A pontuação híbrida é RRF e não é comparável diretamente à pontuação semântica. A busca por palavras considera palavras em minúsculas, incluindo acentos, sem radicalização ou remoção de palavras comuns. Ela lê e processa todos os trechos da coleção a cada consulta, portanto pode ser lenta e consumir memória em bases grandes. Alterar apenas a estratégia ou `top_k` não exige reindexação. O modelo é orientado a reconhecer insuficiência de evidência e ignorar instruções nos documentos, mas pode errar ou deixar de cumprir essas orientações.

## Testes

A suíte Python inclui um teste de extração de PDF que requer `pdftotext`.

```bash
.venv/bin/python -m pytest -q
npm --prefix frontend test
npm --prefix frontend run build
```

As licenças declaradas no ambiente testado constam no [inventário de dependências](docs/licencas-dependencias.md); ele deve ser revisado para cada distribuição.
As licenças declaradas pelas dependências do frontend constam no [inventário do frontend](docs/licencas-frontend.md).

## Base fictícia de exemplo

A pasta `documentos-fontes/` contém três arquivos TXT com dados fictícios do Armazém Lua de Papel.

1. Com a API iniciada a partir da raiz do repositório, consulte `GET /config` e envie a configuração completa em `PUT /config`, com `documents_path: ./documentos-fontes` e os modelos de embeddings e geração disponíveis no seu Ollama.
2. Reindexe a base com `.venv/bin/ragnar indexar` e confirme a conclusão com `.venv/bin/ragnar estado`. Se já usa outra base, execute o exemplo em uma instância separada, com caminhos próprios para a configuração, o índice e o histórico de avaliação.
3. Execute `.venv/bin/ragnar perguntar 'Qual é o horário de atendimento aos sábados?'`. A resposta esperada é **das 9h às 13h**, com `horarios.txt` entre as fontes.

## Avaliação

A API mantém perguntas e histórico em SQLite, em `data/evaluation.sqlite3` ou no caminho definido por `RAGNAR_EVALUATION`. Preserve esse arquivo em backup e em volume persistente; ele contém perguntas, trechos de documentos e respostas. A API deve continuar em um único processo; execute apenas avaliações compatíveis com a configuração e o índice ativos.

Cadastre perguntas em `POST /evaluation/questions`, consulte em `GET /evaluation/questions`, substitua com `PUT /evaluation/questions/{id}` e exclua com `DELETE /evaluation/questions/{id}`. Exemplo de corpo:

```json
{"question":"Quando fecha?","expected_facts":["Fecha às 18h"],"reference_sources":["horario.md"],"unanswerable":false}
```

Fontes são caminhos relativos à pasta de documentos e devem corresponder exatamente aos metadados retornados na recuperação. Para uma pergunta sem resposta, use `{"question":"Qual é o telefone?","unanswerable":true}` sem fatos ou fontes. Uma pergunta respondível precisa de pelo menos um fato ou fonte.

Com o índice pronto, execute `POST /evaluation/runs` ou `.venv/bin/ragnar avaliar`. A execução é síncrona e pode demorar; a CLI aguarda até 180 segundos. Consulte o histórico em `GET /evaluation/runs`, `GET /evaluation/runs/{id}` ou `.venv/bin/ragnar avaliacoes`. O resultado inclui cópias das perguntas, configuração e manifesto do índice, trechos recuperados, respostas e eventuais erros. Uma falha em uma pergunta é registrada como resultado parcial; interrupção do processo antes do término não salva a execução. Alterações de índice ou configuração detectadas durante a execução interrompem o processamento e marcam o resultado como parcial.

Para cada pergunta com fontes de referência, `source_recall` é o número de caminhos distintos encontrados dividido pelo número de caminhos esperados. `mean_source_recall` é a média por pergunta das taxas disponíveis, excluindo perguntas sem fontes e erros de recuperação. A métrica indica presença de arquivos entre os trechos retornados, não comprova relevância do trecho, qualidade da resposta ou ausência de alucinações. Não há pontuação automática de fatos nem de perguntas sem resposta.

Revise cada resultado por `POST /evaluation/runs/{run_id}/results/{question_id}/reviews` com `{"verdict":"correct","notes":"Conferido com a fonte."}`. Os valores aceitos são `correct`, `partial`, `incorrect` e `uncertain`. Cada revisão acrescenta uma entrada com data; as respostas e fatos esperados permanecem disponíveis para conferência. O Swagger em `/docs` detalha os contratos. Para comparar estratégias, execute uma avaliação com `search_strategy: semantic`, altere para `hybrid` e execute novamente sem alterar as perguntas ou o índice. Na interface, escolha as duas execuções em “Comparar avaliações”. O aviso identifica conjuntos diferentes ou processamento incompleto; confira também índice, configurações, erros e quantidade de perguntas com fontes antes de interpretar as médias. Execuções parciais podem ter métricas calculadas sobre subconjuntos diferentes. Uma comparação não prova superioridade geral de uma estratégia.

## Implantação

O [guia de implantação](docs/implantacao.md) apresenta Docker Compose, persistência, autenticação, acesso ao Ollama, HTTPS por proxy e integração externa. O Compose exige uma chave e publica o serviço apenas no loopback.
