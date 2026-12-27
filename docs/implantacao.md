# Implantação do Ragnar

O Compose executa uma única instância e um único worker; não compartilhe seu volume com outra instância. O Ollama é externo. O serviço é publicado somente em `127.0.0.1:8000`; para acesso externo, coloque um proxy HTTPS no mesmo host. Não publique a porta 8000 diretamente.

## Preparação

Instale Docker e o plugin Docker Compose. Crie uma pasta de documentos já existente e legível pelo UID 10001, inclusive nos diretórios pais. Ela será montada em `/app/documents` somente para leitura. Para a primeira execução, no shell onde rodará o Compose:

```bash
export RAGNAR_DOCUMENTS_PATH=/caminho/absoluto/para/documentos
read -rs 'RAGNAR_API_KEY?Chave de acesso: '; echo; export RAGNAR_API_KEY
docker compose up --build -d
```

O comando `read` acima é para zsh. No bash, use `read -rs -p 'Chave de acesso: ' RAGNAR_API_KEY; echo; export RAGNAR_API_KEY`. Gere uma chave aleatória forte de pelo menos 32 caracteres usando `python3 -c 'import secrets; print(secrets.token_urlsafe(32))'` e armazene-a em um gerenciador de segredos. Use apenas letras ASCII, números, hífen e sublinhado. Não compartilhe o terminal ao gerar a chave. Ela fica acessível a administradores do Docker e processos que possam inspecionar o ambiente do container. A imagem recusa iniciar se ela estiver ausente ou for inválida. Para alterar a chave, atualize a variável e recrie o container com `docker compose up -d --force-recreate`. Mantenha `RAGNAR_DOCUMENTS_PATH` definido para os comandos Compose.

O Dockerfile define `RAGNAR_REQUIRE_API_KEY=1` para exigir uma chave válida na inicialização. A credencial é `RAGNAR_API_KEY`, fornecida pelo ambiente ao iniciar o container. O aviso `SecretsUsedInArgOrEnv` sobre `RAGNAR_REQUIRE_API_KEY` é um falso positivo nesse caso, pois o valor gravado na imagem é apenas a flag `1`.

Acesse `http://127.0.0.1:8000/` na própria máquina. Quando solicitado, use usuário `ragnar` e a chave como senha. A interface, Swagger e todos os endpoints exigem as mesmas credenciais. A autenticação HTTP Basic só deve atravessar rede sob HTTPS. A chave concede acesso administrativo completo: não há usuários individuais, níveis de acesso, limitação de tentativas ou auditoria. Restrinja rede, proteja o proxy contra força bruta e considere autenticação adicional se necessário. Navegadores podem manter as credenciais em memória até o fim da sessão; evite computadores compartilhados. Alterar a chave exige que clientes atualizem suas credenciais.

Na configuração da interface, use `/app/documents` como pasta de documentos. Dentro do container `localhost` aponta para o próprio container: para um Ollama no host, teste `http://host.docker.internal:11434`, disponibilizado pelo Compose. No Linux, Ollama precisa escutar em uma interface acessível a partir da rede Docker; seu padrão restrito a loopback pode impedir a conexão. Restrinja o acesso ao Ollama por firewall: ele não deve ficar público. Configure e instale modelos fora do Ragnar; verifique as licenças dos modelos antes do uso. Se usar outro servidor, informe sua URL acessível ao container. Salve e indexe pela interface.

O volume nomeado `ragnar_data` é montado em `/app/data` e contém a configuração YAML, o índice e o SQLite de avaliação. O Chroma persiste `chroma.sqlite3` e os arquivos dos índices vetoriais em `/app/data/index/chroma/`. O arquivo `/app/data/index/manifest.json` identifica a coleção ativa.

O volume sobrevive à recriação do container. Faça backups consistentes com a aplicação parada, incluindo todos os arquivos do volume, e teste sua restauração. Nunca use `docker compose down -v` se quiser preservar os dados. Uma instalação local anterior não é migrada automaticamente; para migrá-la, faça backup e copie configuração, índice e banco juntos, com a aplicação parada, ajustando os caminhos internos e reindexando quando necessário. Leia o arquivo YAML antes de ativar a instância.

## HTTPS por proxy reverso

Exemplo de servidor Nginx no mesmo host, com domínio real apontando para ele e certificado válido já instalado. Ajuste domínio e caminhos. O servidor HTTP redireciona para HTTPS; abra no firewall apenas as portas apropriadas. Configure limites de requisição e proteção contra tentativas de autenticação conforme o ambiente.

```nginx
server {
    listen 80;
    server_name ragnar.example.com;
    return 301 https://$host$request_uri;
}
server {
    listen 443 ssl;
    server_name ragnar.example.com;
    if ($host != ragnar.example.com) { return 444; }
    ssl_certificate /etc/ssl/ragnar/fullchain.pem;
    ssl_certificate_key /etc/ssl/ragnar/privkey.pem;
    client_max_body_size 1m;
    location / {
        proxy_pass http://127.0.0.1:8000;
        proxy_http_version 1.1;
        proxy_set_header Host $http_host;
        proxy_set_header X-Forwarded-Proto https;
        proxy_read_timeout 600s;
    }
}
```

Obtenha e renove os certificados por procedimento próprio do ambiente, valide a configuração com `nginx -t` e confirme que a conexão HTTP externa é redirecionada e que a porta 8000 não está acessível externamente. O exemplo não instala ou configura Nginx nem certificados. Evite registrar o cabeçalho `Authorization` em logs. Respostas protegidas recebem `Cache-Control: no-store`; não configure cache no proxy. Requisições de alteração com cabeçalho `Origin` de outra origem são recusadas; clientes sem `Origin`, como CLI, continuam aceitos. Não permita que o proxy aceite hosts arbitrários ou altere o cabeçalho `Host` para um valor vindo de origem não confiável.

## CLI e integração externa

```bash
export RAGNAR_API_URL=https://ragnar.example.com
# Defina RAGNAR_API_KEY no ambiente sem gravá-la no histórico.
.venv/bin/ragnar estado
.venv/bin/python examples/consulta.py 'Qual é o horário de funcionamento?'
```

O exemplo utiliza `httpx`, já dependência do projeto. Ele recebe a chave pelo ambiente, usa Basic com o usuário `ragnar` e envia `POST /ask`; o certificado HTTPS é verificado pelo cliente. Para teste estritamente local, use `RAGNAR_API_URL=http://127.0.0.1:8000`. Consulte `/docs` para os demais contratos. Não registre a chave nem respostas que possam conter dados sensíveis.

O inventário dos metadados Python da imagem testada está em [licencas-imagem.md](licencas-imagem.md). A imagem-base, pacotes do sistema, frontend e modelos exigem revisão própria antes da distribuição.

## Dependências da imagem

`requirements-production.txt` fixa versões e hashes das dependências Python da imagem, resolvidas para Python 3.12 em Linux amd64. O Docker instala esse arquivo com `--require-hashes` e instala o pacote Ragnar sem resolver novamente suas dependências. As imagens-base são identificadas por digest. A resolução deve ser gerada e validada novamente para outras plataformas e sempre que `pyproject.toml` mudar. Por exemplo, com `pip-tools` 7.7.0 instalado em um ambiente Python 3.12 Linux amd64:

```bash
pip-compile --generate-hashes --no-emit-index-url --output-file=requirements-production.txt pyproject.toml
```

Revise o resultado, audite as versões e reconstrua e teste a imagem após atualizar o lockfile ou os digests. A instalação do próprio pacote usa isolamento de build do pip, cujas dependências não são fixadas nesse arquivo. Pacotes do sistema instalados via `apt` também podem variar; o lockfile e os digests, sozinhos, não garantem builds idênticos.

Os modelos são instalados separadamente. O `qwen3.5:4b` consultado declara [Apache 2.0](https://ollama.com/library/qwen3.5:4b/blobs/7339fa418c9a); o `embeddinggemma` está sujeito aos [termos Gemma](https://ollama.com/library/embeddinggemma:300m/blobs/1adbfec9dcf0), com condições de uso e distribuição. Confira os termos e a versão efetivamente usados antes da distribuição ou oferta como serviço.
