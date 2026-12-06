# Andamento da fase 1

Atualizado em 02/12/2026. Este arquivo registra o estado da execução para retomada em outra sessão; o plano geral permanece em `docs/plano-implementacao.md`.

## Etapa 1.1 — preparação e decisões técnicas

**Concluída como investigação e planejamento; compatibilidade prática das dependências ainda precisa ser validada na etapa 1.2.**

- O diretório contém o plano e `AGENTS.md`; não havia código de aplicação ao iniciar esta etapa. O Git não estava disponível como repositório neste ambiente.
- Python disponível: 3.14.4. O comando `uv` não foi encontrado no PATH. Não foram instalados pacotes nem criados ambientes.
- Organização proposta: `src/ragnar/` para o pacote Python, com módulos separados para núcleo RAG, API, CLI e configuração; `tests/` para testes e `docs/` para documentação. Detalhar submódulos conforme a implementação, sem criar abstrações antecipadas.
- Usar `pyproject.toml` como definição do projeto e ambiente virtual Python; selecionar e fixar versões após resolver e testar as dependências em conjunto. Python 3.14 é o candidato inicial por estar disponível, sujeito à instalação e aos testes de integração.
- A documentação do Haystack descreve `ChromaDocumentStore` com `persist_path` e `ChromaEmbeddingRetriever`, que recebe o vetor da consulta. A integração Ollama oferece componentes de embeddings e geração. Usar embeddings do mesmo modelo para indexação e consulta e evitar depender da função padrão de embeddings do Chroma.
- Candidatas observadas em 02/12/2026: `haystack-ai` 3.5.0, `chroma-haystack` 5.1.1 e `ollama-haystack` 7.0.1. São versões de referência, não um conjunto comprovadamente compatível nem uma fixação definitiva. A compatibilidade entre elas, dependências transitivas e Python 3.14 permanece por verificar na instalação.
- Fontes: [Haystack no PyPI](https://pypi.org/project/haystack-ai/), [integração Chroma no PyPI](https://pypi.org/project/chroma-haystack/), [integração Ollama no PyPI](https://pypi.org/project/ollama-haystack/), [ChromaDocumentStore](https://docs.haystack.deepset.ai/docs/chromadocumentstore) e [referência da integração Ollama](https://docs.haystack.deepset.ai/reference/integrations-ollama).

## Etapa 1.2 — fundação e configuração

**Concluída em 02/12/2026.** Criados o projeto Python, a API FastAPI e a configuração YAML persistente e validada. A API oferece `GET /health`, `GET /config` e `PUT /config`; o Swagger está em `/docs`. Instruções de instalação e execução estão no `README.md`. A configuração padrão não seleciona modelos; a busca disponível na configuração é semântica.

- Python 3.14.4: instalação editável com os extras de desenvolvimento concluída; `pip check` não encontrou conflitos. Fixadas as versões Haystack 3.5.0, integração Chroma 5.1.1 e integração Ollama 7.0.1; suas importações principais foram verificadas. O gerador disponível nesta versão é `OllamaChatGenerator`. A operação real dessas integrações ainda não foi testada.
- Testes: `pytest -q`, dois testes aprovados, incluindo persistência, reinicialização, rejeição de dados inválidos, Swagger e falha de inicialização com configuração inválida. Teste HTTP real: servidor local temporário respondeu `200` em `/health`. O ambiente exigiu execução fora das restrições de rede para instalação e para os testes HTTP locais.
- A configuração não exige modelos escolhidos nesta etapa. Ainda não há índice a comparar: indicação de reindexação e proteção contra vetores incompatíveis devem ser implementadas na etapa 1.3.
- Não há autenticação nesta etapa; executar a API apenas localmente. O YAML não é um armazenamento de segredos. Licenças transitivas e licenças de modelos sugeridos ainda precisam ser verificadas e registradas.

## Etapa 1.3 — indexação e reindexação

**Concluída em 02/12/2026.** A API inicia indexação em segundo plano com `POST /index` e informa progresso, erros, diferenças e necessidade de reindexação com `GET /index`. TXT e Markdown UTF-8 são divididos em trechos com origem e localização; exclusões e links simbólicos são tratados conforme o README. Mudanças na configuração relevante são sinalizadas.

- Cada execução constrói uma nova coleção Chroma e somente a ativa após o sucesso. Arquivos novos, alterados e removidos são identificados por hash, mas todos os trechos são reprocessados. Coleções antigas permanecem no disco; não há limpeza automática.
- A configuração é bloqueada durante a indexação, assim como uma segunda execução concorrente no mesmo processo. Use somente um processo: não há trava entre processos. Interrupções exigem nova execução. Uma mudança de modelo sob o mesmo nome não é detectada automaticamente.
- Testes automatizados: seis testes passaram, com Chroma real e embeddings simulados, incluindo persistência, diferenças, exclusões, configuração incompatível, pasta vazia, falha de embeddings e concorrência. Uma dependência emitiu aviso de depreciação do Python.
- Integração real: com o Ollama local e `embeddinggemma:latest` já instalado, um documento temporário foi dividido em três trechos, processado e persistido no Chroma; fontes foram verificadas. A licença do modelo não foi avaliada e ele não é uma recomendação do projeto.
- Persistem as pendências de registrar as licenças de dependências e modelos sugeridos. Recuperação e geração de respostas pertencem à etapa 1.4.

## Etapa 1.4 — recuperação e perguntas com fontes

**Concluída em 02/12/2026.** `POST /retrieve` retorna trechos com fonte e localização; `POST /ask` gera resposta usando esses trechos como contexto. Consultas recusam índice ausente ou incompatível. Um índice vazio recebe resposta de evidência insuficiente sem acionar o gerador. Erros dos serviços são apresentados sem detalhes internos.

- Testes automatizados com Chroma real e modelos simulados cobrem recuperação, resposta, validação, incompatibilidade, índice vazio e falhas de embeddings e geração.
- Integração real com documentos temporários, `embeddinggemma:latest` e `qwen2.5-coder:1.5b`: a resposta sobre horário foi correta e a pergunta sobre telefone ausente recebeu indicação de falta de evidência. A resposta correta não incluiu a citação numérica solicitada, embora a API tenha retornado o trecho de contexto. O modelo não garante citar fontes nem rejeitar instruções maliciosas; as fontes retornadas são as fornecidas ao modelo, não prova de uso efetivo. Os modelos usados para teste não foram recomendados e suas licenças não foram avaliadas.
- A busca ainda não tem limiar de relevância e pode retornar trechos para perguntas sem resposta. A avaliação sistemática pertence à fase 2.

## Etapas 1.5 e 1.6 — CLI e validação integrada

**Concluídas em 02/12/2026.** A CLI Typer consome a API para consultar estado e configuração, iniciar indexação e fazer perguntas. A URL da API é configurável por `RAGNAR_API_URL`. O README apresenta os comandos e as limitações de operação.

- Dez testes automatizados passaram, incluindo chamadas da CLI e tratamento de erros; `pip check` não encontrou conflitos. Permanece um aviso de depreciação do Chroma no Python 3.14.
- Teste integrado real com API HTTP local, CLI, Chroma e Ollama: configuração pela API, indexação e estado pela CLI, e pergunta respondida pela CLI com a fonte correta. Foram usados documentos temporários e modelos já instalados `embeddinggemma:latest` e `qwen2.5-coder:1.5b`; eles não são recomendações e suas licenças ainda não foram verificadas.
- As licenças declaradas nos metadados do ambiente de desenvolvimento foram registradas em `docs/licencas-dependencias.md`. O inventário não substitui revisão de licenças e deve ser atualizado para a distribuição final. O modelo pode omitir citações e não há garantia contra instruções maliciosas em documentos ou respostas incorretas.

## Próxima etapa

**Fase 2 — avaliação:** executada posteriormente; consulte `docs/andamento-fase-2.md`.

## Pendências gerais da fase 1

As funcionalidades previstas para a fase 1 foram implementadas. As limitações registradas acima e no README permanecem; o andamento posterior consta no registro da fase correspondente.

## Extensão — PDFs com texto

A indexação aceita PDFs com texto extraível pelo `pdftotext`. Os trechos respeitam os limites de cada página e as fontes retornam `page` a partir de 1. Páginas sem texto são ignoradas. Instale `poppler-utils` para execução local ou reconstrua a imagem Docker. Execute a indexação para incluir os PDFs. Os índices existentes de TXT e Markdown continuam consultáveis.

Validação: 18 testes Python e 4 testes React passaram. O frontend e a imagem Docker foram construídos. Em execução local com API, Chroma e Ollama reais, a indexação e consulta de um PDF fictício retornaram as páginas 1 e 3, preservando a numeração após a página vazia. A integração com Ollama foi exercitada no host.

## Extensão — Word e Excel

A indexação aceita `.docx` e `.xlsx`. No Word, o corpo principal fornece parágrafos e linhas de tabelas com suas posições no documento. No Excel, a primeira linha preenchida de cada aba fornece os rótulos das colunas. Cada trecho registra a aba e o intervalo de células. Fórmulas são lidas pelo resultado salvo. Para incluir arquivos `.doc`, `.xls` ou `.xlsb`, siga a conversão documentada no [README](../README.md#indexação).

Validação: 19 testes Python, 4 testes React, build do frontend, build Docker e `pip check` passaram. Uma indexação isolada e uma busca híbrida com Chroma e Ollama reais recuperaram o parágrafo do Word e a faixa de células esperada do Excel. O teste com o Ollama foi executado localmente, no host.

Para usar, atualize as dependências e reinicie a API ou reconstrua a imagem do Compose. Execute a indexação para incluir os arquivos novos no índice ativo.

A inspeção e a remoção de coleções antigas estão registradas na [fase 3](andamento-fase-3.md#extensão--gerenciamento-de-coleções).
