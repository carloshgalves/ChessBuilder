import {useEffect, useState} from 'react'
import {api} from './api'

type Batch = {
 id: number
 name: string
 first_page: number
 last_page: number
 next_page: number
 status: 'pending' | 'done'
 item_ids: number[]
 collection_id: number | null
 errors: {page: number, id?: number, message: string}[]
}

export default function BookBatches({mid, title, page, pages, candidate}: {
 mid: number, title: string, page: number, pages: number, candidate?: {id: number, fen: string | null}
}) {
 const [selection,setSelection]=useState(pages ? 'page' : 'single')
 const [range,setRange]=useState('')
 const [name,setName]=useState('')
 const [jobs,setJobs]=useState<Batch[]>([])
 const [busy,setBusy]=useState(false)
 const [error,setError]=useState('')
 const path='/books/'+mid+'/batches'
 const [revision,setRevision]=useState(0)
 useEffect(()=>{
  const controller=new AbortController()
  let timer:ReturnType<typeof setTimeout>
  async function refresh(){
   try {
    const next=await api<Batch[]>(path,{signal:controller.signal})
    if(controller.signal.aborted)return
    setJobs(next)
    if(next.some(job=>job.status==='pending'))timer=setTimeout(refresh,1000)
   }catch(e){if(!controller.signal.aborted)setError(String(e))}
  }
  void refresh()
  return ()=>{controller.abort();clearTimeout(timer)}
 },[path,revision])
 async function create(){
  setError('')
  const bounds=selection==='range'?/^\s*(\d+)\s*[-–]\s*(\d+)\s*$/.exec(range):null
  if(selection==='range'&&!bounds){setError('Informe um intervalo como 33-150.');return}
  const first=bounds?Number(bounds[1]):page,last=bounds?Number(bounds[2]):page
  if(selection!=='single'&&(first<1||last<first||last>pages)){setError('Confira os limites de páginas do livro.');return}
  if(selection==='single'&&!candidate?.fen){setError('Selecione um diagrama com posição salva.');return}
  const suffix=selection==='single'?'Diagrama '+candidate!.id:first===last?'Página '+first:'Páginas '+first+'–'+last
  const body={name:(name.trim()||title+' · '+suffix).slice(0,120), ...(selection==='single'?{candidate_id:candidate!.id}:{first_page:first,last_page:last})}
  setBusy(true)
  try {
   const job=await api<Batch>(path,{method:'POST',body:JSON.stringify(body)})
   setJobs(previous=>[job,...previous.filter(other=>other.id!==job.id)])
   setRevision(v=>v+1)
   setName('')
  }catch(e){setError(String(e))}
  finally{setBusy(false)}
 }
 return <section className="panel">
  <h2>Coleções e exportação</h2>
  <div className="toolbar">
   <label>Diagramas<select aria-label="Diagramas" value={selection} onChange={e=>setSelection(e.target.value)}>
    <option value="single">Diagrama selecionado</option>
    {pages>0&&<><option value="page">Página atual</option><option value="range">Intervalo de páginas</option></>}
   </select></label>
   {selection==='range'&&<label>Intervalo<input value={range} onChange={e=>setRange(e.target.value)} placeholder="33-150"/></label>}
   <label>Nome da coleção<input maxLength={120} value={name} onChange={e=>setName(e.target.value)}/></label>
   <button disabled={busy||(selection==='single'&&!candidate?.fen)} onClick={()=>void create()}>Salvar lote em Repetição</button>
  </div>
  {error&&<p role="alert">{error}</p>}
  {jobs.map(job=>{
   const pagesTotal=job.last_page-job.first_page+1
   return <div className="toolbar" key={job.id}>
    <strong>{job.name}</strong>
    {job.status==='pending'?<span role="status">{job.next_page-job.first_page}/{pagesTotal} processadas · {job.item_ids.length} exercícios
     <progress aria-label="Progresso do lote" max={pagesTotal} value={job.next_page-job.first_page}/></span>:<span>{job.item_ids.length} exercícios salvos</span>}
    {job.collection_id&&<>
     <a href={'?page=woodpecker&collection='+job.collection_id}>Abrir em Repetição</a>
     <a href={'/api'+path+'/'+job.id+'/download?format=pgn'}>Baixar PGN</a>
     <a href={'/api'+path+'/'+job.id+'/download?format=fen'}>Baixar FEN</a>
    </>}
    {job.errors.length>0&&<details><summary>{job.errors.length} pendências</summary><ul>{job.errors.map((issue,i)=>
     <li key={i}>{issue.page>0?'Página '+issue.page+' · ':''}{issue.id?'Diagrama '+issue.id+' · ':''}{issue.message}</li>)}</ul></details>}
   </div>
  })}
 </section>
}
