# Andamento da fase 2

Atualizado em 02/12/2026. Este arquivo permite retomar o projeto em outra sessão; consulte também `plano-implementacao.md`.

## Implementação

- Perguntas persistidas em SQLite com identificador, fatos esperados, fontes relativas e indicação de ausência de resposta. Cadastro, consulta, atualização e exclusão pela API; snapshots das perguntas preservados nas execuções.
- Avaliação separa recuperação e geração, registra trechos, respostas, erros, configuração e manifesto do índice. A cobertura de fontes por pergunta e sua média são descritas no README; não classificam a correção da geração.
- Revisões humanas são acrescentadas ao resultado, com classificação, comentário e data. Histórico e revisões sobrevivem à reinicialização. Comandos CLI `avaliar` e `avaliacoes` consomem a API.
- API síncrona: execução interrompida antes do término não é salva. Erros por pergunta são registrados como execução parcial. Alterações detectadas no índice ou configuração interrompem a avaliação. A CLI aguarda até 180 segundos.
- SQLite padrão `data/evaluation.sqlite3`, configurável por `RAGNAR_EVALUATION`; preservar o arquivo em backup e volume. Continuar usando um único processo, conforme a fase 1.

## Validação e próximo passo

Testes automatizados: 12 testes passaram, incluindo persistência, revisão, cálculo da cobertura, erros e alteração da configuração. `pip check` não encontrou conflitos. Permanece um aviso de depreciação do Chroma no Python 3.14.

Integração real em dados fictícios: indexação, duas perguntas (uma respondível e uma sem resposta), geração, fontes, revisão e persistência após reinicialização foram verificadas com Chroma e Ollama local. Os modelos utilizados foram `embeddinggemma:latest` e `qwen2.5-coder:1.5b`; a cobertura de fontes esperadas foi 1,0 na pergunta com referência e ambas as respostas foram adequadas nesse exemplo. Isso não estabelece qualidade geral dos modelos.

Consulte as instruções e limitações no README. A fase seguinte é a **fase 3 — administração**, com interface React e gerenciamento de configuração. Busca híbrida e comparação visual de ajustes permanecem para a fase 4. Modelos usados em testes locais não são recomendações e suas licenças não foram avaliadas.
