import {useEffect,useState} from 'react'
import {api} from './api'
type Result={added:number,skipped:number,excluded?:number,errors:{error:string,id?:string}[]}
type ImportPath='/import/sync'|'/import/pgn'
export function syncFeedback(path: ImportPath, result: Result) {
 return path==='/import/sync'&&result.added===0&&result.errors.length===0
  ? 'Sincronização concluída. Nenhuma partida nova para importar. Use Atualizar para consultar a conta novamente.'
  : null
}
type Account={id:number,source:string,username:string}
type SyncStatus={enabled:boolean,daily_removed:number,accounts:{id:number,source:string,username:string,last_success:string|null,status:string,error:string|null,last_added:number,total_added:number}[]}
export default function Import(){const [source,setSource]=useState('chess.com'),[name,setName]=useState(''),[pgnName,setPgnName]=useState(''),[pgn,setPgn]=useState(''),[busy,setBusy]=useState(false),[submission,setSubmission]=useState<{path:ImportPath,result:Result}>(),[error,setError]=useState(''),[accounts,setAccounts]=useState<Account[]>([]),[automatic,setAutomatic]=useState<SyncStatus>();
const refresh=()=>api<Account[]>('/accounts').then(setAccounts).catch(e=>setError(String(e)));
useEffect(()=>{if(location.hash==='#pgn-import')document.getElementById('pgn-import')?.scrollIntoView()},[]);
useEffect(()=>{void refresh();let live=true;const check=()=>api<SyncStatus>('/auto-sync').then(x=>{if(live)setAutomatic(x)}).catch(()=>{});void check();const timer=setInterval(check,15000);return()=>{live=false;clearInterval(timer)}},[]);
async function submit(path:ImportPath,body:object){
 setBusy(true);setError('');setSubmission(undefined)
 try{
  const result=await api<Result>(path,{method:'POST',body:JSON.stringify(body)})
  setSubmission({path,result})
  await refresh()}catch(e){setError(e instanceof Error?e.message:String(e))}finally{setBusy(false)}}
const result=submission?.result
return <section><h1>Importar partidas</h1><p>Sincronize seu histórico ou importe partidas de um arquivo PGN.</p><p>Para registrar uma posição com sua fonte, <a href="?page=books">importe material de estudo (PGN, FEN ou livro em PDF)</a>.</p><div className="panel"><h2>Contas online</h2><p>As contas cadastradas são sincronizadas automaticamente enquanto o backend estiver em execução. Partidas diárias e por correspondência são excluídas.</p>{automatic&&<div className="panel"><strong>{automatic.enabled?"Sincronização automática ativa":"Sincronização automática desativada"}</strong><p>{automatic.daily_removed} partidas diárias removidas do acervo local.</p>{automatic.accounts.map(a=><div key={a.id}><strong>{a.username} · {a.source}</strong><p>{a.status==="running"?"Sincronizando":a.status==="error"?"Nova tentativa programada":"Aguardando próxima consulta"} · {a.total_added} adicionadas automaticamente{a.last_success?" · Última consulta bem-sucedida: "+new Date(a.last_success).toLocaleString("pt-BR"):""}{a.error?" · "+a.error:""}</p></div>)}</div>}<form onSubmit={e=>{e.preventDefault();void submit('/import/sync',{source,username:name})}}><label>Plataforma<select value={source} onChange={e=>setSource(e.target.value)}><option>chess.com</option><option>lichess</option></select></label><label>Usuário<input required value={name} onChange={e=>setName(e.target.value)}/></label><button disabled={busy}>Sincronizar histórico</button></form>{accounts.map(a=><p key={a.id}>{a.source} · {a.username} <button disabled={busy} onClick={()=>void submit('/import/sync',{source:a.source,username:a.username})}>Atualizar</button></p>)}</div><div className="panel" id="pgn-import"><h2>Arquivo PGN</h2><label>Arquivo<input type="file" accept=".pgn,.txt" onChange={async e=>{const f=e.target.files?.[0];if(f)setPgn(await f.text())}}/></label><label>Nome do jogador (opcional)<input aria-describedby="pgn-name-help" value={pgnName} onChange={e=>setPgnName(e.target.value)}/></label><p id="pgn-name-help">Para incluir a partida no treino pessoal, informe seu nome como aparece no PGN, em White ou Black. Deixe em branco para importar uma partida para revisão geral.</p><label>PGN<textarea rows={7} value={pgn} onChange={e=>setPgn(e.target.value)}/></label><button disabled={busy||!pgn.trim()} onClick={()=>void submit('/import/pgn',{pgn,username:pgnName||null})}>Importar</button></div>{busy&&<p role="status">Importação em andamento…</p>}{error&&<p role="alert" className="error">{error}</p>}{submission&&result&&<div className="panel" role="status">
{syncFeedback(submission.path,result)}
<div>{result.added} novas · {result.skipped} existentes · {result.excluded??0} diárias excluídas · {result.errors.length} falhas</div>{result.errors.slice(0,20).map((r,i)=><p key={i}>{r.id} {r.error}</p>)}</div>}</section>}
