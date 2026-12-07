# Avaliação de respostas

Use a [base fictícia](../documentos-fontes/) para reproduzir os exemplos. Consulte o [guia de operação](operacao.md) para preparar o índice. O Swagger em `/docs` descreve os contratos HTTP.

A API mantém perguntas e histórico em SQLite, em `data/evaluation.sqlite3` ou no caminho definido por `RAGNAR_EVALUATION`. Preserve esse arquivo em backup e em volume persistente; ele contém perguntas, trechos de documentos e respostas. A API deve continuar em um único processo; execute apenas avaliações compatíveis com a configuração e o índice ativos.

## Perguntas de avaliação

Cadastre perguntas em `POST /evaluation/questions`, consulte em `GET /evaluation/questions`, substitua com `PUT /evaluation/questions/{id}` e exclua com `DELETE /evaluation/questions/{id}`. Exemplo de corpo:

```json
{"question":"Qual é o horário de atendimento aos sábados?","expected_facts":["Aos sábados, o atendimento é das 9h às 13h."],"reference_sources":["horarios.txt"],"unanswerable":false}
```

Fontes são caminhos relativos à pasta de documentos e devem corresponder exatamente aos metadados retornados na recuperação. Para uma pergunta sem resposta, use `{"question":"Qual é o telefone?","unanswerable":true}` sem fatos ou fontes. Uma pergunta respondível precisa de pelo menos um fato ou fonte.

## Execuções e resultados parciais

Com o índice pronto, execute `POST /evaluation/runs` ou `.venv/bin/ragnar avaliar`. A execução é síncrona e pode demorar; a CLI aguarda até 180 segundos. Consulte o histórico em `GET /evaluation/runs`, `GET /evaluation/runs/{id}` ou `.venv/bin/ragnar avaliacoes`. O resultado inclui cópias das perguntas, configuração e manifesto do índice, trechos recuperados, respostas e eventuais erros. Uma falha em uma pergunta é registrada como resultado parcial; interrupção do processo antes do término não salva a execução. Alterações de índice ou configuração detectadas durante a execução interrompem o processamento e marcam o resultado como parcial.

## Métricas

Para cada pergunta com fontes de referência, `source_recall` é o número de caminhos distintos encontrados dividido pelo número de caminhos esperados. `mean_source_recall` é a média por pergunta das taxas disponíveis, excluindo perguntas sem fontes e erros de recuperação. A métrica indica presença de arquivos entre os trechos retornados, não comprova relevância do trecho, qualidade da resposta ou ausência de alucinações. Não há pontuação automática de fatos nem de perguntas sem resposta.

## Revisão humana e comparação

Revise cada resultado por `POST /evaluation/runs/{run_id}/results/{question_id}/reviews` com `{"verdict":"correct","notes":"Conferido com a fonte."}`. Os valores aceitos são `correct`, `partial`, `incorrect` e `uncertain`. Cada revisão acrescenta uma entrada com data; as respostas e fatos esperados permanecem disponíveis para conferência. O Swagger em `/docs` detalha os contratos. Para comparar estratégias, execute uma avaliação com `search_strategy: semantic`, altere para `hybrid` e execute novamente sem alterar as perguntas ou o índice. Na interface, escolha as duas execuções em “Comparar avaliações”. O aviso identifica conjuntos diferentes ou processamento incompleto; confira também índice, configurações, erros e quantidade de perguntas com fontes antes de interpretar as médias. Execuções parciais podem ter métricas calculadas sobre subconjuntos diferentes. Uma comparação não prova superioridade geral de uma estratégia.
