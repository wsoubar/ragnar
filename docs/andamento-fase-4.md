# Andamento da fase 4

Atualizado em 02/12/2026. Consulte também `plano-implementacao.md` e o README para executar e retomar o projeto.

## Implementação

- A configuração aceita `semantic` e `hybrid`, mantendo `semantic` como padrão para instalações existentes. A troca da estratégia e de `top_k` não altera a assinatura nem exige reindexação.
- A busca híbrida combina candidatos semânticos do Chroma e candidatos por palavras calculados com BM25 sobre os trechos da coleção ativa. A fusão usa Reciprocal Rank Fusion; não compara diretamente as escalas de pontuação. A busca lexical percorre todos os trechos em cada consulta e pode consumir memória e tempo em bases grandes.
- A interface permite selecionar estratégia e comparar duas execuções, com configurações, índice, cobertura, respostas, erros e trechos por pergunta. Um aviso aponta conjuntos diferentes ou incompletos. Resultados antigos continuam disponíveis; a comparação não substitui a revisão humana e não assegura que mudanças no índice ou nas demais configurações sejam irrelevantes.
- Nenhuma migração de SQLite, reindexação obrigatória, dependência nova ou alteração nos dados persistidos foi necessária.

## Validações

- 14 testes Python passaram com Chroma real e embeddings/geração simulados; permanece o aviso de depreciação do Chroma no Python 3.14. Quatro testes React passaram em DOM simulado. O build TypeScript/Vite passou.
- Integração com dados fictícios, Chroma e Ollama reais: indexação única, pergunta ZX900 e execução com as duas estratégias sobre o mesmo índice e pergunta. Ambas recuperaram `protocolo.md`, com cobertura 1,0 e respostas não vazias. É apenas um exemplo, não uma medição de qualidade geral. Os modelos locais `embeddinggemma:latest` e `qwen2.5-coder:1.5b` foram usados para teste, não são recomendações e suas licenças não foram verificadas.
- O navegador integrado continua indisponível. Permanecem pendentes a inspeção visual, responsividade, navegação por teclado e avaliação manual de acessibilidade da interface em navegador real; os testes em DOM simulado não cobrem essas verificações.

## Próximo passo

A fase 5 contempla implantação em container, volumes, autenticação para uso externo, HTTPS por proxy, documentação e exemplo de integração. A API continua destinada ao uso local e a um único processo até a implementação da segurança e da implantação.
