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

## Revisão de dependências e distribuição — 27/12/2026

- O Vitest já havia sido atualizado em 06/12/2026. Nesta revisão, `jsdom` passou de 26 para 31 e o lockfile foi atualizado, eliminando o alerta de `parse5` identificado na auditoria. Em uma cópia isolada, cinco testes React e o build passaram; `npm audit` não encontrou vulnerabilidades na resolução atual.
- `requirements-production.txt` fixa a resolução de produção e hashes para Python 3.12 em Linux amd64. A imagem usa esse arquivo com verificação de hashes e fixa as imagens-base por digest. As 107 versões listadas no lockfile coincidiram com as instaladas na imagem `ragnar:deps-validation-20261227`; `pip` e o próprio Ragnar são adicionais. Os pacotes `apt` e as dependências do isolamento de build do projeto não estão fixados. Instruções e limites estão em [implantacao.md](implantacao.md#dependências-da-imagem).
- A imagem foi construída e os 19 testes Python passaram em container isolado, assim como `pip check`. Na primeira tentativa, o ambiente herdou `RAGNAR_REQUIRE_API_KEY=1` e os testes falharam na inicialização; a repetição desativou essa exigência somente no container de teste. Na máquina local, os 19 testes também passaram com um aviso de depreciação do Chroma. O Ollama não estava acessível; indexação e consulta reais com a imagem nova não foram verificadas.
- Consulta OSV de 27/12/2026 às versões do lockfile identificou avisos em `chromadb 1.5.9` e `orjson 3.13.0`, sem versão corrigida indicada nos avisos consultados. Os avisos do Chroma tratam de endpoints HTTP e autorização por tenant; o Ragnar utiliza `PersistentClient` embutido, sem expor o servidor Chroma. As chamadas Python a `orjson` encontradas no pacote Chroma estão nos módulos de servidor e cliente HTTP, mas o alcance por outras dependências ou código nativo não foi completamente descartado. Não se comprovou exploração no Ragnar. Referências: [Chroma](https://github.com/advisories/GHSA-f4j7-r4q5-qw2c) e [orjson](https://github.com/advisories/GHSA-x24x-6cph-g679).
- O `pip 25.0.1` da imagem-base não integra o lockfile de produção e possui avisos relacionados à instalação de pacotes; a atualização e a validação do ambiente de build permanecem pendentes. Os inventários do frontend e da imagem foram atualizados a partir dos metadados; licenças de sistema, imagens-base e componentes com declaração incompleta ainda requerem revisão. Modelos e condições estão documentados no guia de implantação.
