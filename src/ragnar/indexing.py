"""Indexação de documentos em versões persistentes do Chroma."""

import fnmatch
import hashlib
import json
import os
import re
import subprocess
import tempfile
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from threading import Lock, Thread
from uuid import uuid4

import chromadb
from chromadb.errors import NotFoundError
from haystack import Document
from haystack_integrations.components.embedders.ollama import OllamaDocumentEmbedder
from haystack_integrations.document_stores.chroma import ChromaDocumentStore

from ragnar.office import excel_sections, word_sections


OFFICE_READERS = {'.docx': word_sections, '.xlsx': excel_sections}
SUPPORTED_SUFFIXES = {'.txt', '.md', '.pdf', *OFFICE_READERS}
COLLECTION_NAME = re.compile(r'ragnar_[0-9a-f]{32}')


def signature(settings):
    """Reúne as opções que determinam a compatibilidade de um índice."""
    return {
        "documents_path": str(Path(settings.documents_path).resolve()),
        "embedding_model": settings.embedding_model,
        "ollama_url": str(settings.ollama_url),
        "chunk_size": settings.chunk_size,
        "chunk_overlap": settings.chunk_overlap,
        "exclusions": settings.exclusions,
        "split_version": 1,
    }


def _excluded(path, patterns):
    """Verifica se um caminho ou nome corresponde aos padrões de exclusão."""
    return any(fnmatch.fnmatchcase(path, p) or fnmatch.fnmatchcase(path + '/', p.rstrip('/') + '/')
               or fnmatch.fnmatchcase(Path(path).name, p) for p in patterns)


def _pdf_pages(raw, path):
    """Extrai texto UTF-8 e mantém a posição das páginas vazias."""
    try:
        result = subprocess.run(
            ['pdftotext', '-enc', 'UTF-8', '-', '-'],
            input=raw, capture_output=True, check=True, timeout=120,
        )
    except FileNotFoundError as exc:
        raise ValueError(f"Instale poppler-utils para indexar {path}.") from exc
    except subprocess.TimeoutExpired as exc:
        raise ValueError(f"Tempo limite excedido ao extrair texto de {path}.") from exc
    except subprocess.CalledProcessError as exc:
        raise ValueError(f"Não foi possível ler o PDF {path}. Verifique se está íntegro e sem senha.") from exc
    pages = result.stdout.decode('utf-8').removesuffix('\f').split('\f')
    return [({"page": page}, content) for page, content in enumerate(pages, 1)]


def _sections(raw, suffix, path):
    if suffix == '.pdf':
        return _pdf_pages(raw, path)
    if suffix in OFFICE_READERS:
        try:
            return list(OFFICE_READERS[suffix](raw))
        except Exception as exc:
            raise ValueError(f"Não foi possível ler {path}. Verifique se o arquivo está íntegro e sem senha.") from exc
    return [({}, raw.decode('utf-8'))]


def scan(settings):
    """Lê os formatos suportados e calcula seus hashes."""
    root = Path(settings.documents_path).resolve()
    if not root.is_dir():
        raise ValueError(f"Pasta de documentos não encontrada: {root}")
    result = {}
    def onerror(error):
        """Interrompe a leitura quando a varredura encontra um erro de acesso."""
        raise error
    for current, dirs, files in os.walk(root, followlinks=False, onerror=onerror):
        base = Path(current)
        dirs[:] = sorted(d for d in dirs if not (base / d).is_symlink()
                         and not _excluded((base / d).relative_to(root).as_posix(), settings.exclusions))
        for name in sorted(files):
            file = base / name
            relative = file.relative_to(root).as_posix()
            suffix = file.suffix.lower()
            if file.is_symlink() or suffix not in SUPPORTED_SUFFIXES or _excluded(relative, settings.exclusions):
                continue
            raw = file.read_bytes()
            sections = _sections(raw, suffix, relative)
            result[relative] = (hashlib.sha256(raw).hexdigest(), sections)
    return result


def chunks(files, settings):
    """Divide os textos em trechos sobrepostos e registra sua localização na origem."""
    docs = []
    # Cada novo trecho reutiliza o final do anterior para preservar contexto.
    step = settings.chunk_size - settings.chunk_overlap
    for path, (_, sections) in files.items():
        for location, content in sections:
            for start in range(0, len(content), step):
                text = content[start:start + settings.chunk_size]
                if not text.strip():
                    continue
                meta = {"source": path, "start_char": start, "end_char": start + len(text), **location}
                if not location:
                    meta["start_line"] = content.count('\n', 0, start) + 1
                docs.append(Document(content=text, meta=meta))
                if start + settings.chunk_size >= len(content):
                    break
    return docs


class IndexManager:
    """Gerencia o índice ativo e o estado da indexação em segundo plano."""
    def __init__(self, root, settings_store):
        self.root = Path(root)
        self.settings_store = settings_store
        self.lock = Lock()
        self.readers = Counter()
        self.state = {"status": "idle", "phase": None, "processed": 0, "total": 0, "error": None, "result": None}

    def manifest(self):
        """Lê o manifesto do índice ativo, se ele existir."""
        path = self.root / 'manifest.json'
        if not path.exists():
            return None
        return json.loads(path.read_text(encoding='utf-8'))

    def status(self):
        """Informa o progresso e se a configuração exige uma nova indexação."""
        with self.lock:
            state = dict(self.state)
            manifest = self.manifest()
            state['index_exists'] = manifest is not None
            state['reindex_required'] = manifest is None or manifest['signature'] != signature(self.settings_store.read())
            state['active_index'] = manifest['collection'] if manifest else None
            return state

    def update_config(self, settings):
        """Atualiza a configuração quando não há indexação em andamento."""
        with self.lock:
            if self.state['status'] == 'running':
                raise RuntimeError('A configuração não pode ser alterada durante a indexação.')
            self.settings_store.write(settings)

    def chroma(self):
        return chromadb.PersistentClient(path=str(self.root / 'chroma'))

    def collections(self):
        """Lista apenas coleções do Ragnar, sem carregar seus trechos."""
        with self.lock:
            manifest = self.manifest() or {}
            if not (self.root / 'chroma' / 'chroma.sqlite3').is_file():
                return []
            result = []
            for collection in self.chroma().list_collections():
                if not COLLECTION_NAME.fullmatch(collection.name):
                    continue
                metadata = collection.metadata or {}
                active = collection.name == manifest.get('collection')
                count = None
                if active:
                    count = len(manifest['files'])
                elif 'ragnar_chunk_count' in metadata and collection.count() == metadata['ragnar_chunk_count']:
                    count = metadata['ragnar_file_count']
                result.append({"name": collection.name, "active": active,
                               "created_at": metadata.get('ragnar_created_at'), "file_count": count})
            return sorted(result, key=lambda item: (item['active'], item['created_at'] or '', item['name']), reverse=True)

    def _collection(self, name):
        if not COLLECTION_NAME.fullmatch(name) or not (self.root / 'chroma' / 'chroma.sqlite3').is_file():
            raise NotFoundError('Coleção não encontrada.')
        return self.chroma().get_collection(name)

    def collection_files(self, name):
        """Recupera a lista original ou identifica os arquivos nos trechos antigos."""
        with self.lock:
            collection = self._collection(name)
            manifest = self.manifest() or {}
            if name == manifest.get('collection'):
                return {"files": sorted(manifest['files']), "complete": True}
            metadata = collection.metadata or {}
            if 'ragnar_chunk_count' in metadata and collection.count() == metadata['ragnar_chunk_count']:
                return {"files": json.loads(metadata['ragnar_files']), "complete": True}
            files = set()
            for offset in range(0, collection.count(), 1000):
                batch = collection.get(limit=1000, offset=offset, include=['metadatas'])
                files.update(meta['source'] for meta in batch['metadatas'] if meta and 'source' in meta)
            return {"files": sorted(files), "complete": False}

    def delete_collection(self, name):
        """Exclui uma coleção inativa que não está em uso."""
        with self.lock:
            if self.state['status'] == 'running':
                raise RuntimeError('Aguarde a indexação terminar para remover uma coleção.')
            if name == (self.manifest() or {}).get('collection'):
                raise RuntimeError('A coleção ativa não pode ser removida.')
            if self.readers[name]:
                raise RuntimeError('A coleção está em uso. Tente novamente em instantes.')
            self._collection(name)
            self.chroma().delete_collection(name)

    def start(self):
        """Valida as condições iniciais e inicia a indexação em outra thread."""
        with self.lock:
            if self.state['status'] == 'running':
                raise RuntimeError('Já existe uma indexação em andamento.')
            settings = self.settings_store.read()
            if not settings.embedding_model.strip():
                raise ValueError('Configure um modelo de embeddings antes de indexar.')
            self.state = {"status": "running", "phase": "leitura", "processed": 0, "total": 0, "error": None, "result": None}
            Thread(target=self._run, args=(settings,), daemon=True).start()

    def _run(self, settings):
        """Gera embeddings, grava uma nova coleção e ativa seu manifesto ao concluir."""
        try:
            files = scan(settings)
            old = self.manifest()
            old_files = old['files'] if old else {}
            hashes = {name: item[0] for name, item in files.items()}
            result = {"new": sorted(set(hashes) - set(old_files)),
                      "changed": sorted(k for k in set(hashes) & set(old_files) if hashes[k] != old_files[k]),
                      "removed": sorted(set(old_files) - set(hashes))}
            documents = chunks(files, settings)
            with self.lock:
                self.state.update(phase='embeddings', total=len(documents))
            if documents:
                embedder = OllamaDocumentEmbedder(model=settings.embedding_model, url=str(settings.ollama_url), progress_bar=False)
                embedded = []
                # O processamento em lotes permite acompanhar o progresso no estado da API.
                for i in range(0, len(documents), 32):
                    batch = documents[i:i + 32]
                    output = embedder.run(documents=batch)['documents']
                    if len(output) != len(batch) or any(not doc.embedding for doc in output):
                        raise ValueError('O Ollama não retornou embeddings para todos os trechos.')
                    embedded.extend(output)
                    with self.lock:
                        self.state['processed'] = len(embedded)
                documents = embedded
            collection = 'ragnar_' + uuid4().hex
            # Cada execução cria uma coleção própria; a anterior segue ativa até a troca do manifesto.
            self.root.mkdir(parents=True, exist_ok=True)
            store = ChromaDocumentStore(
                collection_name=collection, persist_path=str(self.root / 'chroma'),
                metadata={
                    "ragnar_created_at": datetime.now(timezone.utc).isoformat(),
                    "ragnar_files": json.dumps(sorted(hashes), ensure_ascii=False),
                    "ragnar_file_count": len(hashes),
                    "ragnar_chunk_count": len(documents),
                },
            )
            if documents:
                store.write_documents(documents)
            else:
                store.count_documents()
            manifest = {"collection": collection, "signature": signature(settings), "files": hashes, "chunks": len(documents)}
            with tempfile.NamedTemporaryFile(mode='w', encoding='utf-8', dir=self.root, delete=False) as stream:
                json.dump(manifest, stream, ensure_ascii=False, indent=2)
                stream.flush()
                os.fsync(stream.fileno())
                temporary = stream.name
            os.replace(temporary, self.root / 'manifest.json')
            with self.lock:
                self.state.update(status='succeeded', phase='concluída', result=result)
        except Exception as exc:
            with self.lock:
                self.state.update(status='failed', phase='erro', error=f'{type(exc).__name__}: {exc}')
