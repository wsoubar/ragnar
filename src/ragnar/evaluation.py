"""Conjunto de avaliação e histórico persistidos por instância."""

import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Literal
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field, model_validator

from ragnar.indexing import signature
from ragnar.query import QueryConflict, QueryUnavailable, answer, retrieve


def now():
    """Retorna o instante atual em UTC no formato ISO 8601."""
    return datetime.now(timezone.utc).isoformat()


class EvaluationQuestion(BaseModel):
    """Define uma pergunta de avaliação e suas expectativas de referência."""
    model_config = ConfigDict(extra='forbid', str_strip_whitespace=True)
    question: str = Field(min_length=1, max_length=10000)
    expected_facts: list[str] = Field(default_factory=list, max_length=100)
    reference_sources: list[str] = Field(default_factory=list, max_length=100)
    unanswerable: bool = False

    @model_validator(mode='after')
    def validate_expectations(self):
        """Valida a consistência entre fatos, fontes e perguntas sem resposta."""
        if any(not item or len(item) > 10000 for item in self.expected_facts + self.reference_sources):
            raise ValueError('Fatos e fontes não podem estar vazios ou exceder 10000 caracteres.')
        if len(set(self.reference_sources)) != len(self.reference_sources):
            raise ValueError('Fontes de referência não podem se repetir.')
        if self.unanswerable and (self.expected_facts or self.reference_sources):
            raise ValueError('Perguntas sem resposta não devem ter fatos ou fontes esperados.')
        if not self.unanswerable and not (self.expected_facts or self.reference_sources):
            raise ValueError('Informe fatos ou fontes esperados, ou marque a pergunta como sem resposta.')
        return self


class Review(BaseModel):
    """Define o parecer humano e suas observações sobre um resultado."""
    model_config = ConfigDict(extra='forbid', str_strip_whitespace=True)
    verdict: Literal['correct', 'incorrect', 'partial', 'uncertain']
    notes: str = Field(default='', max_length=10000)


class EvaluationStore:
    """Persiste perguntas, execuções e revisões em um banco SQLite local."""
    def __init__(self, path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.connect() as db:
            db.executescript('''
                CREATE TABLE IF NOT EXISTS questions (id TEXT PRIMARY KEY, data TEXT NOT NULL, created_at TEXT NOT NULL, updated_at TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS runs (id TEXT PRIMARY KEY, data TEXT NOT NULL, created_at TEXT NOT NULL);
            ''')

    @contextmanager
    def connect(self):
        """Abre uma transação SQLite e garante o fechamento da conexão."""
        db = sqlite3.connect(self.path, timeout=30)
        db.row_factory = sqlite3.Row
        try:
            with db:
                yield db
        finally:
            db.close()

    def questions(self):
        """Lista as perguntas persistidas em ordem de criação."""
        with self.connect() as db:
            rows = db.execute('SELECT * FROM questions ORDER BY created_at, id').fetchall()
        return [dict(id=row['id'], **json.loads(row['data']), created_at=row['created_at'], updated_at=row['updated_at']) for row in rows]

    def save_question(self, question, question_id=None):
        """Cria ou atualiza uma pergunta e retorna o registro salvo."""
        timestamp = now()
        with self.connect() as db:
            if question_id:
                cursor = db.execute('UPDATE questions SET data=?, updated_at=? WHERE id=?',
                                    (question.model_dump_json(), timestamp, question_id))
                if not cursor.rowcount:
                    raise KeyError(question_id)
            else:
                question_id = uuid4().hex
                db.execute('INSERT INTO questions VALUES (?, ?, ?, ?)', (question_id, question.model_dump_json(), timestamp, timestamp))
        return next(q for q in self.questions() if q['id'] == question_id)

    def delete_question(self, question_id):
        """Remove uma pergunta existente pelo identificador."""
        with self.connect() as db:
            if not db.execute('DELETE FROM questions WHERE id=?', (question_id,)).rowcount:
                raise KeyError(question_id)

    def save_run(self, run):
        """Persiste uma execução completa com seus resultados."""
        with self.connect() as db:
            db.execute('INSERT INTO runs VALUES (?, ?, ?)', (run['id'], json.dumps(run, ensure_ascii=False), run['started_at']))

    def runs(self):
        """Lista as execuções da mais recente para a mais antiga."""
        with self.connect() as db:
            rows = db.execute('SELECT data FROM runs ORDER BY created_at DESC, id DESC').fetchall()
        return [json.loads(row['data']) for row in rows]

    def run(self, run_id):
        """Busca uma execução persistida pelo identificador."""
        with self.connect() as db:
            row = db.execute('SELECT data FROM runs WHERE id=?', (run_id,)).fetchone()
        if row is None:
            raise KeyError(run_id)
        return json.loads(row['data'])

    def review(self, run_id, question_id, review):
        """Acrescenta uma revisão humana ao resultado em uma transação."""
        with self.connect() as db:
            # Reserva a escrita antes da leitura para evitar perda de revisões concorrentes.
            db.execute('BEGIN IMMEDIATE')
            row = db.execute('SELECT data FROM runs WHERE id=?', (run_id,)).fetchone()
            if row is None:
                raise KeyError(run_id)
            run = json.loads(row['data'])
            result = next((item for item in run['results'] if item['question']['id'] == question_id), None)
            if result is None:
                raise KeyError(question_id)
            result['reviews'].append({**review.model_dump(), 'reviewed_at': now()})
            db.execute('UPDATE runs SET data=? WHERE id=?', (json.dumps(run, ensure_ascii=False), run_id))
        return result


def evaluate(store, index):
    """Avalia as perguntas, calcula recuperação de fontes e salva o histórico."""
    questions = store.questions()
    if not questions:
        raise ValueError('Cadastre ao menos uma pergunta antes de avaliar.')
    with index.lock:
        settings = index.settings_store.read()
        manifest = index.manifest()
        if manifest is None or manifest['signature'] != signature(settings):
            raise QueryConflict('Não há índice compatível. Execute a indexação.')
    # Registra a configuração e o manifesto usados para tornar o resultado rastreável.
    run = {'id': uuid4().hex, 'started_at': now(), 'finished_at': None, 'status': 'running',
           'settings': settings.model_dump(mode='json'), 'index': manifest, 'results': [], 'summary': None}
    for question in questions:
        result = {'question': question, 'sources': [], 'retrieval': None, 'answer': None,
                  'generation_error': None, 'retrieval_error': None, 'reviews': []}
        try:
            current_settings, sources = retrieve(index, question['question'])
            with index.lock:
                unchanged = index.manifest() == manifest and index.settings_store.read() == settings
            if not unchanged or current_settings != settings:
                raise QueryConflict('Índice ou configuração mudou durante a avaliação.')
            result['sources'] = sources
            expected = question['reference_sources']
            found = sorted(set(expected) & {source['source'] for source in sources})
            # Recall mede a fração das fontes de referência recuperadas, não a correção da resposta.
            result['retrieval'] = {'matched_sources': found, 'reference_count': len(expected),
                                   'source_recall': len(found) / len(expected) if expected else None}
            try:
                result['answer'] = answer(settings, question['question'], sources)
            except (QueryConflict, QueryUnavailable) as exc:
                result['generation_error'] = str(exc)
            with index.lock:
                unchanged = index.manifest() == manifest and index.settings_store.read() == settings
            if not unchanged:
                result['answer'] = None
                result['generation_error'] = 'Índice ou configuração mudou durante a avaliação.'
        except (QueryConflict, QueryUnavailable) as exc:
            result['retrieval_error'] = str(exc)
        run['results'].append(result)
        if any('mudou durante' in (error or '') for error in (result['retrieval_error'], result['generation_error'])):
            break
    recalls = [r['retrieval']['source_recall'] for r in run['results'] if r['retrieval'] and r['retrieval']['source_recall'] is not None]
    run['summary'] = {'questions_total': len(questions), 'questions_processed': len(run['results']),
                      'retrieval_errors': sum(bool(r['retrieval_error']) for r in run['results']),
                      'generation_errors': sum(bool(r['generation_error']) for r in run['results']),
                      'mean_source_recall': sum(recalls) / len(recalls) if recalls else None,
                      'source_recall_questions': len(recalls)}
    run['status'] = 'completed' if len(run['results']) == len(questions) and not run['summary']['retrieval_errors'] and not run['summary']['generation_errors'] else 'partial'
    run['finished_at'] = now()
    store.save_run(run)
    return run
