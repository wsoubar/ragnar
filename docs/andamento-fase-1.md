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

## Próxima etapa

**1.3 — indexação e reindexação:** implementar leitura de TXT/Markdown, exclusões, divisão, embeddings, persistência e detecção de mudanças, com proteção contra índices incompatíveis e validação real quando o Ollama estiver disponível.

## Pendências gerais da fase 1

- 1.3 Indexação e reindexação.
- 1.4 Recuperação e perguntas com fontes.
- 1.5 CLI mínima.
- 1.6 Validação integrada, documentação e revisão.
