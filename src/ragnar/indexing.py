"""Indexação de documentos em versões persistentes do Chroma."""

import fnmatch
import hashlib
import json
import os
import tempfile
from pathlib import Path
from threading import Lock, Thread
from uuid import uuid4

from haystack import Document
from haystack_integrations.components.embedders.ollama import OllamaDocumentEmbedder
from haystack_integrations.document_stores.chroma import ChromaDocumentStore


def signature(settings):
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
    return any(fnmatch.fnmatchcase(path, p) or fnmatch.fnmatchcase(path + '/', p.rstrip('/') + '/')
               or fnmatch.fnmatchcase(Path(path).name, p) for p in patterns)


def scan(settings):
    root = Path(settings.documents_path).resolve()
    if not root.is_dir():
        raise ValueError(f"Pasta de documentos não encontrada: {root}")
    result = {}
    def onerror(error):
        raise error
    for current, dirs, files in os.walk(root, followlinks=False, onerror=onerror):
        base = Path(current)
        dirs[:] = sorted(d for d in dirs if not (base / d).is_symlink()
                         and not _excluded((base / d).relative_to(root).as_posix(), settings.exclusions))
        for name in sorted(files):
            file = base / name
            relative = file.relative_to(root).as_posix()
            if file.is_symlink() or file.suffix.lower() not in {'.txt', '.md'} or _excluded(relative, settings.exclusions):
                continue
            raw = file.read_bytes()
            result[relative] = (hashlib.sha256(raw).hexdigest(), raw.decode('utf-8'))
    return result


def chunks(files, settings):
    docs = []
    step = settings.chunk_size - settings.chunk_overlap
    for path, (_, content) in files.items():
        for start in range(0, len(content), step):
            text = content[start:start + settings.chunk_size]
            if not text.strip():
                continue
            line = content.count('\n', 0, start) + 1
            docs.append(Document(content=text, meta={"source": path, "start_char": start,
                                                     "end_char": start + len(text), "start_line": line}))
            if start + settings.chunk_size >= len(content):
                break
    return docs


class IndexManager:
    def __init__(self, root, settings_store):
        self.root = Path(root)
        self.settings_store = settings_store
        self.lock = Lock()
        self.state = {"status": "idle", "phase": None, "processed": 0, "total": 0, "error": None, "result": None}

    def manifest(self):
        path = self.root / 'manifest.json'
        if not path.exists():
            return None
        return json.loads(path.read_text(encoding='utf-8'))

    def status(self):
        with self.lock:
            state = dict(self.state)
            manifest = self.manifest()
            state['index_exists'] = manifest is not None
            state['reindex_required'] = manifest is None or manifest['signature'] != signature(self.settings_store.read())
            state['active_index'] = manifest['collection'] if manifest else None
            return state

    def update_config(self, settings):
        with self.lock:
            if self.state['status'] == 'running':
                raise RuntimeError('A configuração não pode ser alterada durante a indexação.')
            self.settings_store.write(settings)

    def start(self):
        with self.lock:
            if self.state['status'] == 'running':
                raise RuntimeError('Já existe uma indexação em andamento.')
            settings = self.settings_store.read()
            if not settings.embedding_model.strip():
                raise ValueError('Configure um modelo de embeddings antes de indexar.')
            self.state = {"status": "running", "phase": "leitura", "processed": 0, "total": 0, "error": None, "result": None}
            Thread(target=self._run, args=(settings,), daemon=True).start()

    def _run(self, settings):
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
            self.root.mkdir(parents=True, exist_ok=True)
            store = ChromaDocumentStore(collection_name=collection, persist_path=str(self.root / 'chroma'))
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
