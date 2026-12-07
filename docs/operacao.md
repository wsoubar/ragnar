# Operação do Ragnar

Para executar a aplicação, consulte o [início rápido](../README.md#início-rápido). Os contratos HTTP estão no Swagger, em `/docs`. Para Docker, autenticação e persistência, consulte o [guia de implantação](implantacao.md).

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
