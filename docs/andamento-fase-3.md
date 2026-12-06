# Andamento da fase 3

Atualizado em 02/12/2026. Este arquivo registra o estado para retomada em outra sessão; consulte também `plano-implementacao.md`.

## Implementação

- Frontend React, TypeScript e Vite em `frontend/`, com navegação para indexação, configuração, consultas e avaliação. No desenvolvimento, o Vite encaminha a API; o FastAPI serve `frontend/dist` quando o build existe ao iniciar.
- Configuração editável pela API, com modelos informados pelo nome, avisos sobre reindexação e importação/exportação em YAML e JSON. O arquivo importado é validado e carregado no formulário, mas não ativa a configuração sem salvamento. A exportação usa os dados persistidos.
- A interface inicia e acompanha a indexação, exibe progresso e diferenças, faz perguntas ou recupera trechos e apresenta as fontes candidatas. Não há garantia de que o gerador use todas as fontes ou responda corretamente.
- Avaliação: cadastro, edição e exclusão de perguntas; execução e histórico; consulta de respostas, trechos e cobertura; registro de revisão humana. A exclusão solicita confirmação e preserva o histórico. A execução continua síncrona: interrupção do processo impede o salvamento; o usuário deve aguardar a conclusão.
- As dependências npm estão fixadas em `frontend/package-lock.json`; o inventário das licenças declaradas está em `licencas-frontend.md`. Os artefatos `frontend/node_modules` e `frontend/dist` são locais e ignorados pelo Git.

## Validações

- Build TypeScript/Vite aprovado com Node.js 26; três testes React com DOM simulado verificaram inicialização da indexação, importação sem ativação, configuração, consulta, cadastro, execução de avaliação e revisão. As respostas da API nesses testes são simuladas.
- Treze testes Python passaram, incluindo importação e exportação válidas, arquivo incompleto/inválido e ausência de alteração da configuração durante análise. Permanece um aviso de depreciação do Chroma no Python 3.14.
- HTTP real em serviço temporário com dados fictícios: frontend compilado e Swagger servidos, importação/exportação, indexação, consulta com fonte, avaliação e revisão. Os modelos locais usados foram `embeddinggemma:latest` e `qwen2.5-coder:1.5b`; não são recomendações e suas licenças não foram verificadas.
- Vite temporário serviu HTML e TSX e encaminhou chamadas para a API real. O serviço de navegador integrado estava indisponível: não foi possível inspecionar a apresentação visual, testar com navegador real ou concluir avaliação manual de acessibilidade. Testes em DOM simulado não substituem essas verificações.

## Próxima etapa

Antes ou durante a fase 4, verificar a interface em navegador real, inclusive navegação por teclado, responsividade e fluxos completos. A fase 4 contempla busca híbrida e comparação de execuções; a fase 5 contempla container e segurança para uso externo. Como na fase 1, a API permanece sem autenticação e deve ser usada localmente com um único processo.

## Extensão — gerenciamento de coleções

A seção **Coleções do índice** mostra nomes, coleção ativa, datas registradas e quantidade de arquivos disponível. Clicar no nome abre a lista de caminhos da coleção. As consultas continuam usando a coleção da última indexação bem-sucedida.

O Chroma guarda a data de criação em UTC no metadado `ragnar_created_at` e o catálogo de caminhos em `ragnar_files`. A interface apresenta a data no horário local e lista as inativas com data da mais recente para a mais antiga. Para coleções antigas sem catálogo próprio, a API recupera os caminhos pelos trechos persistidos. A data fica indisponível quando não foi registrada.

A exclusão exige confirmação na interface. A API protege a coleção ativa e bloqueia a operação durante a indexação ou enquanto a coleção está em uso. Os documentos de origem e o SQLite de avaliação são preservados.

Validação: 19 testes Python, com remoção de uma coleção temporária no Chroma e proteção da coleção ativa. Cinco testes React em DOM simulado, incluindo seleção, cancelamento e confirmação, e build TypeScript/Vite passaram. Nenhuma coleção do usuário foi removida. A inspeção em navegador real não foi executada nesta etapa.

## Ajuste dos rótulos de recuperação

Em **Configuração → Recuperação e resposta**, tamanho e sobreposição explicitam a unidade em caracteres. Resultados por consulta indicam a quantidade de trechos. Validação: cinco testes React em DOM simulado e build TypeScript/Vite passaram.

## Última consulta no navegador

A tela **Consultas** salva a pergunta e o resultado da última consulta concluída no `localStorage`. Ao voltar à tela ou recarregar a aplicação no mesmo navegador e endereço, a interface recupera a resposta e as fontes sem repetir a chamada à API. O teste de interface verifica a navegação e a remontagem da aplicação com o resultado salvo. Cinco testes React e o build TypeScript/Vite passaram.

O botão **Nova Consulta** limpa a pergunta, a resposta e as fontes da tela e devolve o foco ao campo. O teste verifica a limpeza, o foco e a preservação da última consulta concluída no navegador. Cinco testes React e o build passaram com esse ajuste.
