# Projeto Ragnar — plano de implementação

Ragnar é o nome provisório. Não altere o nome até receber orientação.

## Objetivo

Criar uma aplicação RAG reutilizável para uma base de documentos por
instância. Ela deve ser acessível por API HTTP, CLI e interface web.

A aplicação deve permitir configurar modelos e avaliar a qualidade
da recuperação e das respostas, para orientar ajustes no RAG.

## Stack

- Python
- FastAPI
- Haystack
- Chroma embutido
- Ollama para execução de modelos
- Typer para CLI
- React + TypeScript + Vite
- Swagger UI
- Docker

Usar componentes open source e registrar as licenças das dependências.
Verificar a licença de cada modelo sugerido. Um modelo funcionar no
Ollama não significa, por si só, que ele seja open source.

## Arquitetura

- O núcleo RAG executa indexação, recuperação, geração e avaliação.
- A API usa o núcleo diretamente e funciona sem a CLI ou o frontend.
- A CLI e o frontend consomem a API.
- Outras aplicações podem consumir a API por HTTP.
- Cada instância atende uma base de documentos.
- Não implementar cadastro de múltiplos projetos na mesma instância.
- Em produção, o FastAPI serve os arquivos gerados pelo React.
- O Ragnar roda em um único container; o Ollama pode rodar fora dele.
- Usar volumes para configuração, índice e dados de avaliação.
- A pasta de documentos precisa estar acessível ao serviço; documentar
  sua montagem no container.

## Configuração

- A configuração ativa será armazenada em YAML persistido em volume.
- A interface e a CLI consultam e alteram a configuração pela API.
- Permitir importar e exportar YAML e JSON.
- Validar a configuração antes de ativá-la.
- Permitir configurar:
  - Pasta de documentos e exclusões.
  - Endereço do Ollama.
  - Modelo de geração.
  - Modelo de embeddings.
  - Tamanho e sobreposição dos trechos.
  - Estratégia de busca e quantidade de resultados.
  - Instruções usadas na geração.

Informar quando uma mudança exigir reindexação. Ao trocar o modelo
de embeddings ou a divisão dos documentos, não misturar vetores
incompatíveis com o índice anterior.

## Indexação

- Começar com TXT e Markdown.
- Dividir documentos em trechos e gerar embeddings.
- Guardar arquivo de origem e localização do trecho como metadados.
- Ignorar diretórios e arquivos configuráveis.
- Acionar a indexação manualmente pela API, CLI ou interface.
- Ao reindexar, identificar arquivos novos, alterados e removidos.
- Informar progresso, sucesso e erros de indexação.
- Preservar o índice ao recriar o container.

## Consulta

Disponibilizar operações para:

1. Recuperar trechos relevantes sem gerar resposta.
2. Fazer uma pergunta e receber resposta com as fontes utilizadas.

Orientar o modelo a responder com base no contexto e informar quando
não houver evidência suficiente. Não tratar essa orientação como
garantia de ausência de erros.

## Avaliação e tuning

A avaliação é parte central do projeto.

- Manter um conjunto de perguntas por base.
- Registrar fatos esperados e fontes de referência.
- Incluir perguntas sem resposta nos documentos.
- Avaliar separadamente recuperação e geração.
- Permitir revisão humana das respostas.
- Registrar configurações, modelos e resultados de cada execução.
- Comparar execuções antes e depois de ajustes.

Começar com busca semântica. Depois, implementar busca híbrida
combinando busca por palavras e busca semântica. Comparar as duas
com o mesmo conjunto de perguntas.

## Interfaces

### API

- Endpoints para configuração, indexação, recuperação, perguntas
  e avaliação.
- Swagger UI em /docs.
- Mensagens de erro claras e contratos documentados.

### CLI

Usar Typer para acessar a API e oferecer comandos para:

- Consultar estado e configuração.
- Iniciar indexação.
- Fazer perguntas.
- Executar avaliações.

### Interface React

Permitir:

- Configurar o Ragnar e escolher modelos.
- Iniciar e acompanhar indexação.
- Fazer perguntas e consultar fontes.
- Executar e comparar avaliações.

## Segurança

- Escutar localmente por padrão no ambiente de desenvolvimento.
- Implementar autenticação por chave para uso externo.
- Documentar o uso de HTTPS por proxy reverso em produção.
- Não colocar credenciais em arquivos versionados ou logs.
- Tratar conteúdo dos documentos como dados, não como instruções
  confiáveis para o sistema.

## Fases

1. Base funcional: configuração, API, Swagger, Chroma, Ollama,
   indexação de TXT/Markdown, perguntas com fontes e CLI mínima.

2. Avaliação: perguntas, fatos esperados, fontes e registro de
   resultados de recuperação e geração.

3. Administração: interface React e gerenciamento de configuração.

4. Tuning: busca híbrida, ajustes e comparação de resultados.

5. Implantação: container único do Ragnar, volumes, segurança,
   documentação e exemplo de integração com uma aplicação externa.

## Forma de trabalho

- Analise o repositório antes de implementar.
- Trabalhe uma fase por vez: implementar, testar, revisar e apresentar.
- Explique como executar e validar cada entrega.
- Use agentes e skills existentes do Codex quando ajudarem em tarefas
  específicas. Não crie agentes ou skills próprios inicialmente.
- Se encontrar incompatibilidade relevante na stack ou no plano,
  apresente o problema e uma recomendação antes de contorná-lo.