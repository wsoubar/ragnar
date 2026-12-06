import { useEffect, useRef, useState, type FormEvent } from 'react'

type Settings = { documents_path: string; exclusions: string[]; ollama_url: string; generation_model: string; embedding_model: string; chunk_size: number; chunk_overlap: number; search_strategy: 'semantic' | 'hybrid'; top_k: number; generation_instructions: string }
type IndexStatus = { status: string; phase: string | null; processed: number; total: number; error: string | null; index_exists: boolean; reindex_required: boolean; active_index: string | null; result: {new: string[]; changed: string[]; removed: string[]} | null }
type Source = { id: number; content: string; source: string; start_line?: number; page?: number; paragraph?: number; table?: number; row?: number; sheet?: string; cell_range?: string; start_char: number; end_char: number; score: number | null }
type EvalQuestion = { id: string; question: string; expected_facts: string[]; reference_sources: string[]; unanswerable: boolean }
type Review = { verdict: string; notes: string; reviewed_at: string }
type EvalResult = { question: EvalQuestion; sources: Source[]; retrieval: {matched_sources: string[]; reference_count: number; source_recall: number | null} | null; answer: string | null; retrieval_error: string | null; generation_error: string | null; reviews: Review[] }
type Run = { index?: {collection: string}; id: string; started_at: string; status: string; results: EvalResult[]; summary: { questions_total: number; questions_processed: number; mean_source_recall: number | null; source_recall_questions: number; retrieval_errors: number; generation_errors: number }; settings: Settings }
type Draft = { question: string; expected_facts: string; reference_sources: string; unanswerable: boolean }
const emptyDraft: Draft = { question: '', expected_facts: '', reference_sources: '', unanswerable: false }
const lines = (s: string) => s.split('\n').map(x => x.trim()).filter(Boolean)
const date = (s: string) => new Date(s).toLocaleString('pt-BR')
const percent = (n: number | null) => n === null ? 'Não aplicável' : `${Math.round(n * 100)}%`

async function api<T>(path: string, method = 'GET', body?: unknown): Promise<T> {
  let response: Response
  try { response = await fetch(path, { method, headers: body === undefined ? undefined : {'Content-Type': 'application/json'}, body: body === undefined ? undefined : JSON.stringify(body) }) }
  catch { throw new Error('Não foi possível conectar à API. Verifique se ela está em execução.') }
  if (!response.ok) {
    let message = `Erro HTTP ${response.status}.`
    try { const data = await response.json(); if (typeof data.detail === 'string') message = data.detail; else if (Array.isArray(data.detail)) message = data.detail.map((d: {msg?: string}) => d.msg).join('; ') } catch { /* mensagem padrão */ }
    throw new Error(message)
  }
  if (response.status === 204) return undefined as T
  return response.json() as Promise<T>
}

function sourceLocation(source: Source) {
  if (source.sheet != null) return `Aba ${source.sheet} · ${source.cell_range}`
  if (source.table != null) return `Tabela ${source.table} · linha ${source.row}`
  if (source.paragraph != null) return `Parágrafo ${source.paragraph}`
  if (source.page != null) return `Página ${source.page}`
  return source.start_line != null ? `Linha ${source.start_line}` : 'Trecho'
}

function SourceList({sources}: {sources: Source[]}) {
  if (!sources.length) return <p className="muted">Nenhum trecho retornado.</p>
  return <div className="source-list">{sources.map((s, i) => <article className="source" key={`${s.source}-${s.start_char}-${i}`}><div className="source-title"><strong>[{s.id}] {s.source}</strong><span>{sourceLocation(s)} · caracteres {s.start_char}–{s.end_char}</span></div><p>{s.content}</p></article>)}</div>
}

function Config({onChanged}: {onChanged: () => void}) {
  const [config, setConfig] = useState<Settings | null>(null)
  const [exclusions, setExclusions] = useState('')
  const [message, setMessage] = useState('')
  const [busy, setBusy] = useState(false)
  const [format, setFormat] = useState<'yaml' | 'json'>('yaml')
  useEffect(() => { api<Settings>('/config').then(c => { setConfig(c); setExclusions(c.exclusions.join('\n')) }).catch(e => setMessage(e.message)) }, [])
  function field<K extends keyof Settings>(key: K, value: Settings[K]) { setConfig(c => c ? {...c, [key]: value} : c); setMessage('') }
  async function save(e: FormEvent) { e.preventDefault(); if (!config) return; setBusy(true); setMessage(''); try { const c = await api<Settings>('/config', 'PUT', {...config, exclusions: lines(exclusions)}); setConfig(c); setMessage('Configuração salva. Verifique o estado do índice.'); onChanged() } catch (err) { setMessage((err as Error).message) } finally { setBusy(false) } }
  async function importFile(file?: File) { if (!file) return; setBusy(true); try { const type = file.name.toLowerCase().endsWith('.json') ? 'json' : 'yaml'; const parsed = await api<Settings>('/config/parse', 'POST', {format: type, content: await file.text()}); setConfig(parsed); setExclusions(parsed.exclusions.join('\n')); setMessage('Arquivo validado e carregado no formulário. Salve para ativar.'); } catch (err) { setMessage((err as Error).message) } finally { setBusy(false) } }
  if (!config) return <div role="status">{message || 'Carregando configuração…'}</div>
  return <div className="page"><div className="section-heading"><div><p className="eyebrow">ADMINISTRAÇÃO</p><h1>Configuração</h1><p className="lead">Ajuste como sua base é lida, indexada e consultada.</p></div><span className="badge">1 base por instância</span></div>
    <form onSubmit={save} className="stack"><section className="card"><div className="card-heading"><div><span className="step">01</span><h2>Base de documentos</h2><p>Informe o caminho acessível pelo servidor e o que deve ser ignorado.</p></div></div><div className="fields"><label className="wide">Pasta de documentos<input required value={config.documents_path} onChange={e => field('documents_path', e.target.value)} placeholder="./documents" /></label><label className="wide">Exclusões <span>um padrão por linha</span><textarea rows={3} value={exclusions} onChange={e => setExclusions(e.target.value)} placeholder={'rascunhos/*\n*.tmp'} /></label></div></section>
    <section className="card"><div className="card-heading"><div><span className="step">02</span><h2>Modelos e conexão</h2><p>Use os nomes dos modelos disponíveis no Ollama configurado.</p></div></div><div className="fields"><label className="wide">Endereço do Ollama<input type="url" required value={config.ollama_url} onChange={e => field('ollama_url', e.target.value)} /></label><label>Modelo de embeddings<input value={config.embedding_model} onChange={e => field('embedding_model', e.target.value)} placeholder="Nome do modelo" /></label><label>Modelo de geração<input value={config.generation_model} onChange={e => field('generation_model', e.target.value)} placeholder="Nome do modelo" /></label></div></section>
    <section className="card"><div className="card-heading"><div><span className="step">03</span><h2>Recuperação e resposta</h2><p>Alterar a divisão ou o modelo de embeddings exige reindexação.</p></div></div><div className="fields"><label>Tamanho dos trechos (em caracteres)<input type="number" min="1" required value={config.chunk_size} onChange={e => field('chunk_size', Number(e.target.value))} /></label><label>Sobreposição (em caracteres)<input type="number" min="0" required value={config.chunk_overlap} onChange={e => field('chunk_overlap', Number(e.target.value))} /></label><label>Resultados por consulta (em trechos)<input type="number" min="1" max="100" required value={config.top_k} onChange={e => field('top_k', Number(e.target.value))} /></label><label>Estratégia<select value={config.search_strategy} onChange={e => field('search_strategy', e.target.value as Settings['search_strategy'])}><option value="semantic">Semântica</option><option value="hybrid">Híbrida (semântica + palavras)</option></select></label><label className="wide">Instruções de geração<textarea rows={3} value={config.generation_instructions} onChange={e => field('generation_instructions', e.target.value)} /></label></div></section>
    <div className="action-row"><button className="primary" disabled={busy} type="submit">Salvar configuração <span>↗</span></button><span className="muted">As alterações serão validadas antes de salvar.</span></div></form>
    <section className="card compact"><h2>Importar e exportar</h2><p>Importar preenche o formulário; a configuração só é ativada após salvar. A exportação contém a configuração salva.</p><div className="action-row"><label className="file-label">Importar arquivo<input type="file" accept=".json,.yaml,.yml,application/json,text/yaml" onChange={e => { void importFile(e.target.files?.[0]); e.target.value = '' }} disabled={busy}/></label><label className="inline-label">Formato <select value={format} onChange={e => setFormat(e.target.value as 'yaml' | 'json')}><option value="yaml">YAML</option><option value="json">JSON</option></select></label><a className="button secondary" href={`/config/export/${format}`}>Exportar configuração</a></div></section>{message && <div className="notice" role="status">{message}</div>}</div>
}

type IndexCollection = { name: string; active: boolean; created_at: string | null; file_count: number | null }
type CollectionFiles = { files: string[]; complete: boolean }

function IndexCollections({status}: {status: IndexStatus | null}) {
  const [collections, setCollections] = useState<IndexCollection[] | null>(null)
  const [selected, setSelected] = useState<IndexCollection | null>(null)
  const [files, setFiles] = useState<CollectionFiles | null>(null)
  const [listError, setListError] = useState('')
  const [actionError, setActionError] = useState('')
  const [confirming, setConfirming] = useState(false)
  const [removing, setRemoving] = useState(false)
  const [message, setMessage] = useState('')
  const activeName = status?.active_index
  const running = status?.status === 'running'
  const selectedName = selected?.name

  useEffect(() => {
    let current = true
    setListError('')
    api<IndexCollection[]>('/index/collections').then(result => {
      if (current) setCollections(result)
    }).catch(error => {
      if (current) setListError(error.message)
    })
    return () => { current = false }
  }, [activeName, running])

  useEffect(() => {
    if (!selectedName) return
    let current = true
    api<CollectionFiles>(`/index/collections/${encodeURIComponent(selectedName)}/files`).then(result => {
      if (current) setFiles(result)
    }).catch(error => {
      if (current) setActionError(error.message)
    })
    return () => { current = false }
  }, [selectedName])

  function select(collection: IndexCollection) {
    if (collection.name === selectedName) return
    setSelected(collection)
    setFiles(null)
    setActionError('')
    setMessage('')
    setConfirming(false)
  }

  async function remove(name: string) {
    setRemoving(true)
    setActionError('')
    try {
      await api(`/index/collections/${encodeURIComponent(name)}`, 'DELETE')
      setCollections(items => items?.filter(item => item.name !== name) ?? [])
      setSelected(null)
      setFiles(null)
      setConfirming(false)
      setMessage(`Coleção ${name} removida.`)
    } catch (error) {
      setActionError((error as Error).message)
    } finally {
      setRemoving(false)
    }
  }

  const active = activeName === undefined ? selected?.active : selectedName === activeName
  return <section className="card">
    <div className="card-heading"><h2>Coleções do índice</h2></div>
    {listError && <p className="error" role="alert">{listError}</p>}
    {!collections && !listError && <p role="status">Carregando coleções…</p>}
    {collections?.length === 0 && <p className="muted">Nenhuma coleção criada.</p>}
    {!!collections?.length && <div className="collection-table"><table>
      <thead><tr><th scope="col">Nome</th><th scope="col">Data da indexação</th><th scope="col">Arquivos</th></tr></thead>
      <tbody>{collections.map(collection => <tr key={collection.name}>
        <td><button className="text-button collection-name" disabled={removing} aria-pressed={selectedName === collection.name} onClick={() => select(collection)}>{collection.name}</button>
          {collection.active && <span className="badge">Ativa</span>}</td>
        <td>{collection.created_at ? date(collection.created_at) : 'Indisponível'}</td>
        <td>{collection.file_count ?? (selectedName === collection.name ? files?.files.length : null) ?? '—'}</td>
      </tr>)}</tbody>
    </table></div>}
    {selectedName && <div className="collection-files">
      <h3>Arquivos de {selectedName}</h3>
      {actionError && <p className="error" role="alert">{actionError}</p>}
      {!files && !actionError && <p role="status">Carregando arquivos…</p>}
      {files && <>
        {!files.complete && <p className="muted">Lista recuperada dos trechos disponíveis na coleção antiga.</p>}
        {files.files.length ? <ul>{files.files.map(file => <li key={file}>{file}</li>)}</ul> : <p>Nenhum arquivo encontrado.</p>}
      </>}
      <div className="action-row">
        {active ? <span className="muted">Coleção em uso nas consultas.</span> : confirming ? <>
          <span>Remover permanentemente esta coleção do índice?</span>
          <button className="secondary danger" disabled={removing || running} onClick={() => void remove(selectedName)}>Confirmar remoção</button>
          <button className="text-button" disabled={removing} onClick={() => setConfirming(false)}>Cancelar</button>
        </> : <button className="secondary danger" disabled={running} onClick={() => {setActionError(''); setConfirming(true)}}>Remover coleção</button>}
      </div>
    </div>}
    {message && <p role="status">{message}</p>}
  </section>
}

function IndexPage({status, refresh}: {status: IndexStatus | null; refresh: () => void}) {
  const [message, setMessage] = useState(''); const [busy, setBusy] = useState(false)
  async function start() { setBusy(true); setMessage(''); try { await api('/index', 'POST'); setMessage('Indexação iniciada.'); refresh() } catch(e) { setMessage((e as Error).message) } finally { setBusy(false) } }
  return <div className="page"><div className="section-heading"><div><p className="eyebrow">BASE DE CONHECIMENTO</p><h1>Indexação</h1><p className="lead">Acompanhe o processamento dos documentos da sua base.</p></div></div><div className="metrics"><div className="metric"><span>ESTADO</span><strong>{status?.status === 'running' ? 'Em andamento' : status?.status === 'succeeded' ? 'Concluída' : status?.status === 'failed' ? 'Falhou' : 'Aguardando'}</strong><small>{status?.phase || 'Nenhuma tarefa em andamento'}</small></div><div className="metric"><span>ÍNDICE ATIVO</span><strong>{status?.index_exists ? 'Disponível' : 'Não criado'}</strong><small>{status?.reindex_required ? 'Reindexação necessária' : 'Configuração compatível'}</small></div><div className="metric"><span>PROGRESSO</span><strong>{status?.processed ?? 0} <em>/ {status?.total ?? 0}</em></strong><small>trechos processados</small></div></div><section className="card"><div className="card-heading"><div><h2>Processar documentos</h2><p>Arquivos TXT, Markdown, PDF com texto, DOCX e XLSX são processados em uma nova coleção. O índice anterior permanece ativo até a conclusão.</p></div></div><div className="progress"><span style={{width: `${status?.total ? Math.min(100, status.processed / status.total * 100) : 0}%`}} /></div><div className="action-row"><button className="primary" onClick={start} disabled={busy || status?.status === 'running'}>{status?.status === 'running' ? 'Indexação em andamento…' : 'Iniciar indexação'} <span>↗</span></button><button className="text-button" onClick={refresh}>Atualizar estado</button></div>{status?.error && <p className="error" role="alert">{status.error}</p>}{message && <p role="status">{message}</p>}</section>{status?.result && <section className="card"><h2>Última execução</h2><div className="change-grid">{([['Novos', status.result.new], ['Alterados', status.result.changed], ['Removidos da base', status.result.removed]] as [string, string[]][]).map(([label, files]) => <div key={label}><strong>{files.length}</strong><span>{label}</span>{files.map(f => <small key={f}>{f}</small>)}</div>)}</div></section>}<IndexCollections status={status} /></div>
}

type QueryResult = {answer?: string; sources: Source[]}
type SavedQuery = {question: string; result: QueryResult}
const lastQueryKey = 'ragnar.last-query.v1'

function loadLastQuery(): SavedQuery | null {
  try {
    const saved = JSON.parse(window.localStorage.getItem(lastQueryKey) ?? 'null') as SavedQuery | null
    if (typeof saved?.question !== 'string' || !Array.isArray(saved.result?.sources)) return null
    if (saved.result.answer !== undefined && typeof saved.result.answer !== 'string') return null
    return saved.result.sources.every(source => typeof source?.source === 'string') ? saved : null
  } catch {
    return null
  }
}

function Ask() {
  const [lastQuery, setLastQuery] = useState(loadLastQuery)
  const [question, setQuestion] = useState(lastQuery?.question ?? '')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const result = lastQuery?.result
  const questionInput = useRef<HTMLTextAreaElement>(null)

  function newQuery() {
    setQuestion('')
    setLastQuery(null)
    setError('')
    questionInput.current?.focus()
  }

  async function submit(mode: 'ask' | 'retrieve') {
    const submittedQuestion = question.trim()
    if (!submittedQuestion) {
      setError('Digite uma pergunta.')
      return
    }
    setBusy(true)
    setError('')
    try {
      const result = await api<QueryResult>(`/${mode}`, 'POST', {question: submittedQuestion})
      const saved = {question: submittedQuestion, result}
      setLastQuery(saved)
      try {
        window.localStorage.setItem(lastQueryKey, JSON.stringify(saved))
      } catch {
        // O resultado continua disponível na tela se o navegador impedir a gravação.
      }
    } catch (error) {
      setError((error as Error).message)
    } finally {
      setBusy(false)
    }
  }
  return <div className="page"><div className="section-heading"><div><p className="eyebrow">EXPLORAR A BASE</p><h1>Consultas</h1><p className="lead">Faça uma pergunta ou examine os trechos recuperados.</p></div></div><section className="card"><label>Sua pergunta<textarea ref={questionInput} rows={4} value={question} onChange={e => setQuestion(e.target.value)} placeholder="O que você gostaria de saber sobre seus documentos?" maxLength={10000} /></label><div className="action-row"><button className="primary" disabled={busy} onClick={() => void submit('ask')}>{busy ? 'Consultando…' : 'Gerar resposta'} <span>↗</span></button><button className="secondary" disabled={busy} onClick={() => void submit('retrieve')}>Apenas recuperar trechos</button><button className="secondary" disabled={busy} onClick={newQuery}>Nova Consulta</button></div>{error && <p className="error" role="alert">{error}</p>}</section>{result && <><section className="card"><div className="card-heading"><div><span className="step">RESULTADO</span><h2>{result.answer === undefined ? 'Trechos recuperados' : 'Resposta'}</h2></div></div>{result.answer !== undefined && <p className="answer">{result.answer}</p>}<p className="muted">As fontes são trechos candidatos, não garantia de uso pelo modelo.</p><SourceList sources={result.sources} /></section></>}</div>
}

function ResultCard({result, runId, onReviewed}: {result: EvalResult; runId: string; onReviewed: () => void}) {
  const [verdict, setVerdict] = useState('correct'); const [notes, setNotes] = useState(''); const [busy, setBusy] = useState(false); const [error, setError] = useState('')
  async function review(e: FormEvent) { e.preventDefault(); setBusy(true); setError(''); try { await api(`/evaluation/runs/${runId}/results/${result.question.id}/reviews`, 'POST', {verdict, notes}); setNotes(''); onReviewed() } catch(e) { setError((e as Error).message) } finally { setBusy(false) } }
  return <article className="result"><div className="result-head"><h3>{result.question.question}</h3><span className="badge">{result.question.unanswerable ? 'Sem resposta esperada' : 'Com resposta esperada'}</span></div>{result.question.expected_facts.length > 0 && <p><strong>Fatos esperados:</strong> {result.question.expected_facts.join(' · ')}</p>}<p><strong>Fontes de referência:</strong> {result.question.reference_sources.join(', ') || 'Nenhuma'}</p><p><strong>Cobertura de fontes:</strong> {percent(result.retrieval?.source_recall ?? null)}</p>{result.retrieval_error && <p className="error">Recuperação: {result.retrieval_error}</p>}{result.generation_error && <p className="error">Geração: {result.generation_error}</p>}<div className="answer-box"><strong>Resposta gerada</strong><p>{result.answer || 'Resposta indisponível.'}</p></div><details><summary>Ver trechos recuperados ({result.sources.length})</summary><SourceList sources={result.sources} /></details><div className="review-list">{result.reviews.map((r, i) => <p key={i}><strong>Revisão: {r.verdict}</strong> · {date(r.reviewed_at)}{r.notes ? ` — ${r.notes}` : ''}</p>)}</div><form onSubmit={review} className="review-form"><label>Revisão humana<select value={verdict} onChange={e => setVerdict(e.target.value)}><option value="correct">Correta</option><option value="partial">Parcial</option><option value="incorrect">Incorreta</option><option value="uncertain">Incerta</option></select></label><label>Observação<input value={notes} onChange={e => setNotes(e.target.value)} maxLength={10000} placeholder="Opcional" /></label><button className="secondary" disabled={busy}>Registrar revisão</button></form>{error && <p className="error" role="alert">{error}</p>}</article>
}

function CompareRuns({runs}: {runs: Run[]}) {
  const [leftId, setLeftId] = useState(''); const [rightId, setRightId] = useState('')
  const left = runs.find(r => r.id === leftId); const right = runs.find(r => r.id === rightId)
  const questionKey = (q: EvalQuestion) => JSON.stringify([q.id, q.question, q.expected_facts, q.reference_sources, q.unanswerable])
  const sameQuestions = left && right && left.summary.questions_total === right.summary.questions_total && left.results.length === left.summary.questions_total && right.results.length === right.summary.questions_total && left.results.map(r => questionKey(r.question)).sort().join('\n') === right.results.map(r => questionKey(r.question)).sort().join('\n')
  const runLabel = (r: Run) => `${date(r.started_at)} · ${r.settings.search_strategy === 'hybrid' ? 'Híbrida' : 'Semântica'} · ${r.id.slice(0, 8)}`
  return <section className="card"><div className="card-heading"><h2>Comparar avaliações</h2><p>Selecione duas execuções para comparar estratégias, configuração e resultados por pergunta.</p></div>
    <div className="fields"><label>Primeira execução<select value={leftId} onChange={e => setLeftId(e.target.value)}><option value="">Selecione</option>{runs.map(r => <option key={r.id} value={r.id}>{runLabel(r)}</option>)}</select></label><label>Segunda execução<select value={rightId} onChange={e => setRightId(e.target.value)}><option value="">Selecione</option>{runs.map(r => <option key={r.id} value={r.id}>{runLabel(r)}</option>)}</select></label></div>
    {left && right && <><p role="status" className={sameQuestions ? 'muted' : 'error'}>{sameQuestions ? 'As execuções contêm o mesmo conjunto de perguntas.' : 'Atenção: perguntas diferentes ou execução incompleta; as métricas podem não ser comparáveis.'}</p>
      <div className="comparison-grid">{[left, right].map((run, i) => <div className="answer-box" key={i}><strong>{i === 0 ? 'Primeira' : 'Segunda'} · {runLabel(run)}</strong><p>Estado: {run.status === 'completed' ? 'Concluída' : 'Parcial'} · Cobertura média: {percent(run.summary.mean_source_recall)} ({run.summary.source_recall_questions} perguntas com fontes)</p><p>Índice: {run.index?.collection || 'Não informado'} · Resultados: {run.settings.top_k} · Embeddings: {run.settings.embedding_model || 'Não informado'} · Geração: {run.settings.generation_model || 'Não informado'}</p><details><summary>Ver configuração registrada</summary><pre className="comparison-config">{JSON.stringify(run.settings, null, 2)}</pre></details></div>)}</div>
      {Array.from(new Map([...left.results, ...right.results].map(r => [r.question.id, r.question])).values()).map(q => <div className="result" key={q.id}><h3>{q.question}</h3><div className="comparison-grid">{[left, right].map((run, i) => { const result = run.results.find(r => r.question.id === q.id); return <div key={i}><strong>{i === 0 ? 'Primeira' : 'Segunda'}</strong>{result ? <><p><strong>Pergunta:</strong> {result.question.question}</p><p><strong>Fatos esperados:</strong> {result.question.expected_facts.join(' · ') || 'Nenhum'} · <strong>Fontes de referência:</strong> {result.question.reference_sources.join(', ') || 'Nenhuma'} · {result.question.unanswerable ? 'Sem resposta esperada' : 'Com resposta esperada'}</p><p>Cobertura: {percent(result.retrieval?.source_recall ?? null)} · Fontes: {result.sources.map(s => s.source).join(', ') || 'Nenhuma'}</p>{result.retrieval_error && <p className="error">Recuperação: {result.retrieval_error}</p>}{result.generation_error && <p className="error">Geração: {result.generation_error}</p>}<p className="comparison-answer">{result.answer || 'Resposta indisponível.'}</p><details><summary>Ver trechos ({result.sources.length})</summary><SourceList sources={result.sources} /></details></> : <p>Resultado não processado nesta execução.</p>}</div> })}</div></div>)}
    </>}
  </section>
}

function Evaluation() {
  const [questions, setQuestions] = useState<EvalQuestion[]>([]); const [runs, setRuns] = useState<Run[]>([]); const [selected, setSelected] = useState<Run | null>(null); const [draft, setDraft] = useState<Draft>(emptyDraft); const [editing, setEditing] = useState<string | null>(null); const [busy, setBusy] = useState(false); const [error, setError] = useState(''); const [message, setMessage] = useState('')
  async function reload() { const [qs, rs] = await Promise.all([api<EvalQuestion[]>('/evaluation/questions'), api<Run[]>('/evaluation/runs')]); setQuestions(qs); setRuns(rs); return rs }
  useEffect(() => { reload().catch(e => setError(e.message)) }, [])
  async function save(e: FormEvent) { e.preventDefault(); setBusy(true); setError(''); setMessage(''); try { await api(editing ? `/evaluation/questions/${editing}` : '/evaluation/questions', editing ? 'PUT' : 'POST', {question: draft.question, expected_facts: draft.unanswerable ? [] : lines(draft.expected_facts), reference_sources: draft.unanswerable ? [] : lines(draft.reference_sources), unanswerable: draft.unanswerable}); setDraft(emptyDraft); setEditing(null); await reload(); setMessage('Pergunta salva.') } catch(e) { setError((e as Error).message) } finally { setBusy(false) } }
  async function remove(id: string) { if (!window.confirm('Excluir esta pergunta do conjunto? O histórico de avaliações será preservado.')) return; setBusy(true); setError(''); try { await api(`/evaluation/questions/${id}`, 'DELETE'); if (editing === id) {setEditing(null); setDraft(emptyDraft)} await reload(); setMessage('Pergunta excluída do conjunto.') } catch(e) { setError((e as Error).message) } finally { setBusy(false) } }
  async function run() { setBusy(true); setError(''); setMessage('Avaliação em andamento. Aguarde a conclusão.'); try { const r = await api<Run>('/evaluation/runs', 'POST'); setSelected(r); await reload(); setMessage(r.status === 'completed' ? 'Avaliação concluída.' : 'Avaliação concluída com pendências. Confira os resultados.') } catch(e) { setError((e as Error).message); setMessage('') } finally { setBusy(false) } }
  async function refreshSelected() { if (!selected) return; try { const r = await api<Run>(`/evaluation/runs/${selected.id}`); setSelected(r); await reload() } catch(e) { setError((e as Error).message) } }
  return <div className="page"><div className="section-heading"><div><p className="eyebrow">QUALIDADE DAS RESPOSTAS</p><h1>Avaliação</h1><p className="lead">Construa seu conjunto de perguntas e revise os resultados.</p></div><button className="primary" disabled={busy || !questions.length} onClick={run}>{busy ? 'Aguarde…' : 'Executar avaliação'} <span>↗</span></button></div>{message && <div className="notice" role="status">{message}</div>}{error && <div className="notice error" role="alert">{error}</div>}
    <section className="card"><div className="card-heading"><div><span className="step">CONJUNTO DE AVALIAÇÃO</span><h2>{editing ? 'Editar pergunta' : 'Adicionar pergunta'}</h2><p>Defina fatos e caminhos de fontes de referência, ou marque uma pergunta sem resposta na base.</p></div></div><form onSubmit={save}><div className="fields"><label className="wide">Pergunta<input required maxLength={10000} value={draft.question} onChange={e => setDraft({...draft, question: e.target.value})} placeholder="Ex.: Qual é o horário de funcionamento?" /></label><label className="check wide"><input type="checkbox" checked={draft.unanswerable} onChange={e => setDraft({...draft, unanswerable: e.target.checked})} /> Não há resposta nos documentos</label>{!draft.unanswerable && <><label>Fatos esperados <span>um por linha</span><textarea rows={3} value={draft.expected_facts} onChange={e => setDraft({...draft, expected_facts: e.target.value})} /></label><label>Fontes de referência <span>um caminho relativo por linha</span><textarea rows={3} value={draft.reference_sources} onChange={e => setDraft({...draft, reference_sources: e.target.value})} placeholder="guia/horarios.md" /></label></>}</div><div className="action-row"><button className="primary" disabled={busy}>{editing ? 'Salvar alterações' : 'Adicionar pergunta'} <span>↗</span></button>{editing && <button type="button" className="text-button" onClick={() => {setEditing(null); setDraft(emptyDraft)}}>Cancelar edição</button>}</div></form></section>
    <section className="card"><div className="card-heading inline"><div><h2>Perguntas cadastradas</h2><p>O histórico preserva uma cópia das perguntas usadas em cada execução.</p></div><span className="count">{questions.length}</span></div>{!questions.length && <div className="empty">Nenhuma pergunta cadastrada ainda.</div>}<div className="question-list">{questions.map(q => <div className="question-item" key={q.id}><div><strong>{q.question}</strong><p>{q.unanswerable ? 'Sem resposta esperada' : `${q.expected_facts.length} fatos · ${q.reference_sources.length} fontes`}</p></div><div className="row-actions"><button className="text-button" disabled={busy} onClick={() => {setEditing(q.id); setDraft({question: q.question, expected_facts: q.expected_facts.join('\n'), reference_sources: q.reference_sources.join('\n'), unanswerable: q.unanswerable}); window.scrollTo({top: 0, behavior: 'smooth'})}}>Editar</button><button className="text-button danger" disabled={busy} onClick={() => void remove(q.id)}>Excluir</button></div></div>)}</div></section>
    <section className="card"><div className="card-heading inline"><div><h2>Histórico de avaliações</h2><p>Selecione uma execução para inspecionar e revisar seus resultados.</p></div><span className="count">{runs.length}</span></div>{!runs.length && <div className="empty">Nenhuma avaliação executada.</div>}<div className="run-list">{runs.map(r => <button className={`run-item ${selected?.id === r.id ? 'selected' : ''}`} key={r.id} onClick={() => setSelected(r)}><span><strong>{date(r.started_at)}</strong><small>{r.status === 'completed' ? 'Concluída' : 'Parcial'} · {r.summary.questions_processed}/{r.summary.questions_total} perguntas</small></span><span>Cobertura {percent(r.summary.mean_source_recall)} <b>→</b></span></button>)}</div></section>
    {runs.length >= 2 && <CompareRuns runs={runs} />}
    {selected && <section className="card"><div className="card-heading"><div><span className="step">EXECUÇÃO · {date(selected.started_at)}</span><h2>Resultados</h2><p>Cobertura média: {percent(selected.summary.mean_source_recall)} em {selected.summary.source_recall_questions} perguntas com fontes. A métrica não avalia a correção da resposta.</p><p>Estratégia: {selected.settings.search_strategy === 'hybrid' ? 'Híbrida' : 'Semântica'} · Embeddings: {selected.settings.embedding_model || 'Não informado'} · Geração: {selected.settings.generation_model || 'Não informado'}</p></div></div>{selected.results.map(r => <ResultCard key={r.question.id} result={r} runId={selected.id} onReviewed={() => void refreshSelected()} />)}</section>}</div>
}

const sections = [ {id: 'index', label: 'Visão geral', icon: '◫'}, {id: 'config', label: 'Configuração', icon: '⚙'}, {id: 'ask', label: 'Consultas', icon: '⌕'}, {id: 'evaluation', label: 'Avaliação', icon: '◎'} ] as const
type Page = typeof sections[number]['id']
export default function App() {
  const [page, setPage] = useState<Page>('index'); const [status, setStatus] = useState<IndexStatus | null>(null); const [connection, setConnection] = useState('Conectando')
  async function refresh() { try { setStatus(await api<IndexStatus>('/index')); setConnection('API conectada') } catch { setConnection('API indisponível') } }
  useEffect(() => { void refresh(); const id = window.setInterval(() => void refresh(), 3000); return () => window.clearInterval(id) }, [])
  return <div className="shell"><aside className="sidebar"><div className="brand"><div className="brand-mark">R<span>✳</span></div><div><strong>ragnar</strong><small>DOCUMENT INTELLIGENCE</small></div></div><div className="side-label">ESPAÇO DE TRABALHO</div><nav aria-label="Navegação principal">{sections.map(s => <button key={s.id} className={page === s.id ? 'nav-item active' : 'nav-item'} onClick={() => setPage(s.id)} aria-current={page === s.id ? 'page' : undefined}><span className="nav-icon" aria-hidden="true">{s.icon}</span>{s.label}{page === s.id && <span className="nav-arrow">↗</span>}</button>)}</nav><div className="side-bottom"><div className="side-note"><span className="side-note-icon">✳</span><strong>Uma base, mais clareza.</strong><p>Transforme seus documentos em conhecimento acessível.</p></div><div className="connection"><span className={connection === 'API conectada' ? 'dot' : 'dot offline'} />{connection}</div></div></aside><main><header className="topbar"><span>RAGNAR <b>/</b> {sections.find(s => s.id === page)?.label.toUpperCase()}</span><div><span className="dot" /> AMBIENTE LOCAL</div></header><div className="content">{page === 'index' && <IndexPage status={status} refresh={() => void refresh()} />}{page === 'config' && <Config onChanged={() => void refresh()} />}{page === 'ask' && <Ask />}{page === 'evaluation' && <Evaluation />}</div><footer><span>RAGNAR <b>·</b> SUA BASE DE CONHECIMENTO</span><span>PROJETADO PARA EXPLORAR COM CONFIANÇA</span></footer></main></div>
}
