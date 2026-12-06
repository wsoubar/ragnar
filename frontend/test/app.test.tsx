// @vitest-environment jsdom
import React from 'react'
import {afterEach, beforeEach, describe, expect, it, vi} from 'vitest'
import {cleanup, render, screen, waitFor, within} from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import {JSDOM} from 'jsdom'
import App from '../src/App'

const config = {documents_path:'./documents', exclusions:[], ollama_url:'http://localhost:11434/', generation_model:'modelo', embedding_model:'vetor', chunk_size:500, chunk_overlap:50, search_strategy:'semantic', top_k:5, generation_instructions:'Responda com base nos documentos.'}
const status = {status:'idle', phase:null, processed:0, total:0, error:null, index_exists:false, reindex_required:true, active_index:null, result:null}
let questions: Record<string, unknown>[]
let runs: Record<string, unknown>[]
let savedConfig: typeof config
let collections: {name: string; active: boolean; created_at: string | null; file_count: number | null}[]
const response = (value: unknown, code = 200) => new Response(code === 204 ? null : JSON.stringify(value), {status:code, headers:{'Content-Type':'application/json'}})

beforeEach(() => {
  vi.stubGlobal('localStorage', new JSDOM('', {url: 'http://localhost:8000'}).window.localStorage)
  questions = []; runs = []; savedConfig = {...config}; collections = []
  vi.stubGlobal('fetch', vi.fn(async (path: string, options: RequestInit = {}) => {
    const method = options.method || 'GET'; const body = options.body ? JSON.parse(options.body as string) : undefined
    if (path === '/index' && method === 'GET') return response(status)
    if (path === '/index' && method === 'POST') return response({message:'ok'}, 202)
    if (path === '/index/collections') return response(collections)
    if (path === '/index/collections/colecao-antiga/files') return response({files:['manual.pdf'], complete:false})
    if (path === '/index/collections/colecao-antiga' && method === 'DELETE') {
      collections = []
      return response(null, 204)
    }
    if (path === '/config' && method === 'GET') return response(savedConfig)
    if (path === '/config' && method === 'PUT') {savedConfig = body; return response(savedConfig)}
    if (path === '/config/parse') return response({...config, documents_path:'/importado'})
    if (path === '/ask') return response({answer:'Fecha às 18h. [1]', sources:[{id:1, source:'horario.md', start_line:1, start_char:0, end_char:20, content:'Fecha às 18h.'}, {id:2, source:'manual.pdf', page:3, start_char:0, end_char:12, content:'Dias úteis.'}, {id:3, source:'guia.docx', paragraph:2, start_char:0, end_char:10, content:'Atendimento'}, {id:4, source:'estoque.xlsx', sheet:'Janeiro', cell_range:'B3:C3', start_char:0, end_char:10, content:'Caderno'}]})
    if (path === '/retrieve') return response({sources:[]})
    if (path === '/evaluation/questions' && method === 'GET') return response(questions)
    if (path === '/evaluation/questions' && method === 'POST') { questions.push({id:'q1', ...body}); return response(questions[0], 201) }
    if (path === '/evaluation/runs' && method === 'GET') return response(runs)
    if (path === '/evaluation/runs' && method === 'POST') { const run = {id:'r1', started_at:'2026-12-02T12:00:00Z', status:'completed', settings:config, summary:{questions_total:1, questions_processed:1, mean_source_recall:1, source_recall_questions:1, retrieval_errors:0, generation_errors:0}, results:[{question:questions[0], sources:[], retrieval:{matched_sources:['horario.md'], reference_count:1, source_recall:1}, answer:'Fecha às 18h.', retrieval_error:null, generation_error:null, reviews:[]}]}; runs = [run]; return response(run, 201) }
    if (path.endsWith('/reviews')) { (runs[0].results as Array<{reviews: unknown[]}>)[0].reviews.push({...body, reviewed_at:'2026-12-02T12:00:00Z'}); return response({},201) }
    if (path === '/evaluation/runs/r1') return response(runs[0])
    return response({detail:'não encontrado'},404)
  }))
})
afterEach(() => { cleanup(); vi.unstubAllGlobals() })

describe('interface administrativa', () => {
  it('abre os arquivos de uma coleção e exige confirmação antes de remover', async () => {
    collections = [{name:'colecao-antiga', active:false, created_at:null, file_count:null}]
    const user = userEvent.setup()
    render(<App />)
    await user.click(await screen.findByRole('button', {name:'colecao-antiga'}))
    await screen.findByText('manual.pdf')
    await user.click(screen.getByRole('button', {name:'Remover coleção'}))
    await user.click(screen.getByRole('button', {name:'Cancelar'}))
    expect(screen.getByText('manual.pdf')).toBeTruthy()
    await user.click(screen.getByRole('button', {name:'Remover coleção'}))
    await user.click(screen.getByRole('button', {name:'Confirmar remoção'}))
    await screen.findByText('Nenhuma coleção criada.')
  })

  it('importa configuração sem ativá-la antes de salvar e inicia indexação', async () => {
    const user = userEvent.setup(); render(<App />)
    await user.click(screen.getByRole('button', {name:/Iniciar indexação/}))
    await screen.findByText('Indexação iniciada.')
    await user.click(screen.getByRole('button', {name:'Configuração'}))
    await screen.findByLabelText('Pasta de documentos')
    const file = new File(['{}'], 'config.json', {type:'application/json'})
    Object.defineProperty(file, 'text', {value: async () => '{}'})
    await user.upload(screen.getByLabelText('Importar arquivo'), file)
    await screen.findByText('Arquivo validado e carregado no formulário. Salve para ativar.')
    expect((screen.getByLabelText('Pasta de documentos') as HTMLInputElement).value).toBe('/importado')
    expect(savedConfig.documents_path).toBe('./documents')
  })
  it('edita e salva configuração, e consulta fontes', async () => {
    const user = userEvent.setup(); const {unmount} = render(<App />)
    await screen.findByText('Reindexação necessária')
    await user.click(screen.getByRole('button', {name:'Configuração'}))
    const path = await screen.findByLabelText('Pasta de documentos')
    await user.clear(path); await user.type(path, '/base')
    await user.click(screen.getByRole('button', {name:/Salvar configuração/}))
    await screen.findByText('Configuração salva. Verifique o estado do índice.')
    expect(savedConfig.documents_path).toBe('/base')
    await user.selectOptions(screen.getByLabelText('Estratégia'), 'hybrid')
    await user.click(screen.getByRole('button', {name:/Salvar configuração/}))
    await waitFor(() => expect(savedConfig.search_strategy).toBe('hybrid'))
    await user.click(screen.getByRole('button', {name:'Consultas'}))
    await user.type(screen.getByLabelText('Sua pergunta'), 'Quando fecha?')
    await user.click(screen.getByRole('button', {name:/Gerar resposta/}))
    expect(await screen.findByText('Fecha às 18h. [1]')).toBeTruthy()
    expect(screen.getByText('[1] horario.md')).toBeTruthy()
    expect(screen.getByText(/Linha 1/)).toBeTruthy()
    expect(screen.getByText('[2] manual.pdf')).toBeTruthy()
    expect(screen.getByText(/Página 3/)).toBeTruthy()
    expect(screen.getByText(/Parágrafo 2/)).toBeTruthy()
    expect(screen.getByText(/Aba Janeiro · B3:C3/)).toBeTruthy()
    await user.click(screen.getByRole('button', {name:'Visão geral'}))
    await user.click(screen.getByRole('button', {name:'Consultas'}))
    expect((screen.getByLabelText('Sua pergunta') as HTMLTextAreaElement).value).toBe('Quando fecha?')
    expect(screen.getByText('Fecha às 18h. [1]')).toBeTruthy()

    unmount()
    render(<App />)
    await user.click(screen.getByRole('button', {name:'Consultas'}))
    expect((screen.getByLabelText('Sua pergunta') as HTMLTextAreaElement).value).toBe('Quando fecha?')
    expect(screen.getByText('[1] horario.md')).toBeTruthy()
    const question = screen.getByLabelText('Sua pergunta') as HTMLTextAreaElement
    const savedQuery = window.localStorage.getItem('ragnar.last-query.v1')
    await user.click(screen.getByRole('button', {name:'Nova Consulta'}))
    expect(question.value).toBe('')
    expect(document.activeElement).toBe(question)
    expect(screen.queryByText('Fecha às 18h. [1]')).toBeNull()
    expect(screen.queryByText('[1] horario.md')).toBeNull()
    expect(window.localStorage.getItem('ragnar.last-query.v1')).toBe(savedQuery)
    expect(vi.mocked(fetch).mock.calls.filter(([path]) => path === '/ask')).toHaveLength(1)
  })
  it('cadastra pergunta, executa avaliação e registra revisão', async () => {
    const user = userEvent.setup(); render(<App />)
    await user.click(screen.getByRole('button', {name:'Avaliação'}))
    await user.type(await screen.findByLabelText('Pergunta'), 'Quando fecha?')
    await user.type(screen.getByLabelText(/Fontes de referência/), 'horario.md')
    await user.click(screen.getByRole('button', {name:/Adicionar pergunta/}))
    await screen.findByText('Pergunta salva.')
    await user.click(screen.getByRole('button', {name:/Executar avaliação/}))
    await screen.findByText('Avaliação concluída.')
    const result = screen.getByText('Resposta gerada').closest('article')!
    expect(within(result).getByText('Fecha às 18h.')).toBeTruthy()
    await user.type(within(result).getByLabelText('Observação'), 'Conferido')
    await user.click(within(result).getByRole('button', {name:'Registrar revisão'}))
    await waitFor(() => expect(screen.getByText(/Revisão: correct/)).toBeTruthy())
  })
  it('compara execuções e alerta quando as perguntas são diferentes', async () => {
    const q = {id:'q1', question:'Quando fecha?', expected_facts:[], reference_sources:['horario.md'], unanswerable:false}
    const result = {question:q, sources:[], retrieval:{matched_sources:[], reference_count:1, source_recall:0}, answer:'Resposta', retrieval_error:null, generation_error:null, reviews:[]}
    const summary = {questions_total:1, questions_processed:1, mean_source_recall:0, source_recall_questions:1, retrieval_errors:0, generation_errors:0}
    runs = [
      {id:'r1', started_at:'2026-12-02T12:00:00Z', status:'completed', settings:config, summary, results:[result]},
      {id:'r2', started_at:'2026-12-02T13:00:00Z', status:'completed', settings:{...config, search_strategy:'hybrid'}, summary, results:[{...result, question:{...q, question:'Outra pergunta?'}}]},
    ]
    const user = userEvent.setup(); render(<App />)
    await user.click(screen.getByRole('button', {name:'Avaliação'}))
    await user.selectOptions(await screen.findByLabelText('Primeira execução'), 'r1')
    await user.selectOptions(screen.getByLabelText('Segunda execução'), 'r2')
    expect(screen.getByText(/perguntas diferentes ou execução incompleta/)).toBeTruthy()
    expect(screen.getByText(/Primeira ·/)).toBeTruthy()
    expect(screen.getByText(/Segunda ·/)).toBeTruthy()
  })

})
