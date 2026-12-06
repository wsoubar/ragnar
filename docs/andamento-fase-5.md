# Andamento da fase 5

Atualizado em 02/12/2026. A fase de implantação foi implementada; os limites das validações estão abaixo. Consulte [implantacao.md](implantacao.md) para execução, segurança, backups e integração.

## Entregas

- Dockerfile de múltiplas etapas compila o frontend e monta a aplicação em um container Python com usuário não privilegiado. Compose publica apenas no loopback, monta os documentos em leitura e usa um volume para configuração, índice e SQLite. Executa um único worker e exige chave.
- Autenticação HTTP Basic protege API, frontend e Swagger quando `RAGNAR_API_KEY` está configurada. A imagem exige chave com pelo menos 32 caracteres ASCII permitidos. Operações com `Origin` diferente do host são recusadas, e respostas protegidas não devem ser armazenadas em cache. A CLI envia a chave pelo ambiente.
- O guia inclui proxy HTTPS, Ollama externo, gestão de chave, limites da segurança, backup e integração. `examples/consulta.py` exemplifica chamada autenticada. O inventário Python da imagem construída está em `licencas-imagem.md`.

## Validações e pendências

- 17 testes Python passaram, incluindo autenticação, origem e CLI; há aviso de depreciação do Chroma em Python 3.14. Quatro testes React passaram. O build do frontend passou no Docker; `docker compose config --quiet` passou e a imagem foi construída.
- Um container isolado com documentos e volume de teste respondeu com a interface, exigiu chave, gravou configuração e pergunta de avaliação e recusou origem diferente. A configuração e a pergunta persistiram após reinício e criação de outro container com o mesmo volume. Ambos os containers de teste foram parados; o volume, imagem e containers de teste permanecem para inspeção. O índice não foi exercitado nesse teste de recriação.
- O Ollama do host recusou conexão a partir da rede Docker. Não foi feita indexação ou consulta fim a fim do container com o Ollama, nem se alterou sua configuração. É necessário disponibilizar o Ollama em uma interface acessível ao container e protegida por firewall antes dessa validação.
- O exemplo de proxy não foi implantado nem validado com certificado, domínio e HTTPS reais. A interface, a autenticação Basic do navegador, a responsividade e a acessibilidade ainda precisam de inspeção manual em navegador real.
- `npm audit` identificou três vulnerabilidades em dependências de desenvolvimento: duas críticas (Vitest e sua dependência tinypool) e uma moderada (`@vitest/mocker`). O frontend compilado é copiado para a imagem final sem as dependências de desenvolvimento. Avaliar atualização compatível e riscos do ambiente de desenvolvimento antes de executar ferramentas expostas a redes não confiáveis.
- A imagem usa dependências Python sem lockfile: versões podem variar em novas construções. O inventário registra declarações dos metadados, não constitui auditoria jurídica e não cobre imagem-base, bibliotecas do sistema ou modelos.

## Retomada

Em 06/12/2026, o Ragnar em Docker acessou o Ollama local do Ubuntu por um encaminhamento temporário com `socat`, limitado ao IP do container na rede Compose. O UFW registrou o bloqueio inicial e o acesso funcionou após a liberação específica da interface, origem, destino e porta TCP. A API indexou um PDF em 311 trechos, recuperou cinco fontes e retornou uma resposta usando o Ollama local. O acesso depende do encaminhamento em execução e dos endereços da rede Docker.

Validar a persistência do índice ao recriar o container e o HTTPS do ambiente de destino. Avaliar atualização das dependências de desenvolvimento e revisar licenças para distribuição. Não há próxima fase definida no plano original.
