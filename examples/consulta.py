"""Exemplo de aplicação externa que consulta uma instância Ragnar por HTTPS."""

import os
import sys

import httpx


def main():
    """Envia uma pergunta autenticada e apresenta a resposta com suas fontes."""
    url = os.environ['RAGNAR_API_URL'].rstrip('/')
    key = os.environ['RAGNAR_API_KEY']
    question = ' '.join(sys.argv[1:])
    if not question:
        raise SystemExit('Informe uma pergunta como argumento.')
    with httpx.Client(auth=('ragnar', key), timeout=180.0) as client:
        response = client.post(f'{url}/ask', json={'question': question})
        response.raise_for_status()
        result = response.json()
    print(result['answer'])
    for source in result['sources']:
        print(f"[{source['id']}] {source['source']}:{source['start_line']}")


if __name__ == '__main__':
    main()
