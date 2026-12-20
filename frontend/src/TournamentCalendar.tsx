import {useEffect,useState} from 'react'
import {api} from './api'
type Entry={id:number,name:string,start_date:string,end_date:string,status:'interested'|'registered',venue:string,url:string,notes:string,tournament_id:number|null,event_id:number|null}
type Tournament={id:number,name:string,start_date:string,end_date:string}
type Imported={id:number,title:string,url:string}
const today=()=>{const d=new Date();return d.getFullYear()+'-'+String(d.getMonth()+1).padStart(2,'0')+'-'+String(d.getDate()).padStart(2,'0')}
const blank=():Entry=>({id:0,name:'',start_date:today(),end_date:today(),status:'interested',venue:'',url:'',notes:'',tournament_id:null,event_id:null})
export default function TournamentCalendar(){
 const [entries,setEntries]=useState<Entry[]>([]),[tournaments,setTournaments]=useState<Tournament[]>([]),[imported,setImported]=useState<Imported[]>([]),[form,setForm]=useState<Entry>(blank),[filter,setFilter]=useState('all')
 const [busy,setBusy]=useState(true),[status,setStatus]=useState(''),[error,setError]=useState(''),[reloadFailed,setReloadFailed]=useState(false)
 async function refresh(signal?:AbortSignal){
  const [e,t,i]=await Promise.all([
   api<Entry[]>('/my-profile/calendar',{signal}),api<Tournament[]>('/tournaments',{signal}),api<Imported[]>('/chess-results/events',{signal}),
  ])
  if(signal?.aborted)return
  setEntries(e);setTournaments(t);setImported(i)
 }
 useEffect(()=>{
  const controller=new AbortController()
  void refresh(controller.signal).catch(e=>{
   if(!controller.signal.aborted){setError('Falha ao carregar a agenda. '+e.message);setReloadFailed(true)}
  }).finally(()=>{if(!controller.signal.aborted)setBusy(false)})
  return ()=>controller.abort()
 },[])
 async function reloadAgenda(){
  if(busy)return
  setBusy(true);setError('');setStatus('Atualizando a agenda…')
  try{
   await refresh()
   setStatus('Agenda atualizada.');setReloadFailed(false)
  }catch(e){
   setStatus('');setError('Falha ao atualizar a agenda. '+String(e));setReloadFailed(true)
  }finally{setBusy(false)}
 }
 async function write(method:'POST'|'PUT'|'DELETE',id:number,body?:Entry&{resolve_dates?:'align'|'unlink'}){
  if(busy)return
  const removing=method==='DELETE'
  const confirmation=removing?'Evento removido.':'Evento salvo.'
  setBusy(true);setError('');setStatus(removing?'Removendo evento…':'Salvando evento…')
  try{
   await api('/my-profile/calendar'+(id?'/'+id:''),{method,body:body&&JSON.stringify(body)})
  }catch(e){
   setStatus('');setError((removing?'Falha ao remover o evento. ':'Falha ao salvar o evento. ')+String(e))
   setBusy(false)
   return
  }

  setStatus(confirmation+' Atualizando a agenda…')
  try{
   await refresh()
   setStatus(confirmation+' Agenda atualizada.');setReloadFailed(false)
  }catch{
   setStatus(confirmation)
   setError('Falha ao atualizar a agenda. Use “Atualizar agenda” para recarregar a lista.')
   setReloadFailed(true)
  }finally{
   if(method==='POST'||form.id===id)setForm(blank())
   setBusy(false)
  }
 }
 function change<K extends keyof Entry>(k:K,value:Entry[K]){setForm(f=>({...f,[k]:value}))}
 function conflict(e:Entry){
  const source=tournaments.find(t=>t.id===e.tournament_id)
  if(!source||(source.start_date===e.start_date&&source.end_date===e.end_date))return null
  function resolve(align:boolean){
   if(!window.confirm(align?'Usar as datas do torneio?':'Manter datas locais e remover o vínculo?'))return
   void write('PUT',e.id,{...e,tournament_id:align?e.tournament_id:null,resolve_dates:align?'align':'unlink'})
  }
  return <div role="alert">Datas divergentes. Torneio de {source.start_date} a {source.end_date}.
   <div className="toolbar"><button disabled={busy} onClick={()=>resolve(true)}>Alinhar datas</button>
   <button disabled={busy} onClick={()=>resolve(false)}>Desvincular</button></div></div>
 }
 const visible=entries.filter(e=>filter==='all'||e.status===filter)
 return <section className="competitive-calendar"><h2>Calendário competitivo</h2><p>Organize torneios de interesse e inscrições confirmadas. Marcar como inscrito é um registro local, não realiza inscrição externa.</p>
 <div className="toolbar"><button aria-pressed={filter==='all'} onClick={()=>setFilter('all')}>Todos</button><button aria-pressed={filter==='registered'} onClick={()=>setFilter('registered')}>Inscritos</button><button aria-pressed={filter==='interested'} onClick={()=>setFilter('interested')}>Interessados</button><button disabled={busy} onClick={()=>setForm(blank())}>Novo evento</button></div>
 <div className="review-grid"><div className="panel"><h3>Agenda</h3>{visible.map(e=><div key={e.id}><h3>{e.name}</h3>{conflict(e)}{e.notes&&<p>{e.notes}</p>}<p>{e.start_date} a {e.end_date} · {e.status==='registered'?'Inscrito':'Interessado'} {e.end_date<today()?'· Encerrado':''}</p><p>{e.venue} {e.url&&<a href={e.url} target="_blank" rel="noreferrer">Página do evento</a>}</p><div className="toolbar"><button disabled={busy} onClick={()=>setForm(e)}>Editar</button><button disabled={busy} onClick={()=>void write('PUT',e.id,{...e,status:e.status==='registered'?'interested':'registered'})}>{e.status==='registered'?'Marcar interesse':'Marcar inscrição'}</button><button disabled={busy} onClick={()=>{if(window.confirm('Remover evento da agenda?'))void write('DELETE',e.id)}}>Remover</button></div><hr/></div>)}{!visible.length&&<p>Nenhum torneio nesta lista.</p>}</div>
 <div className="panel"><h3>{form.id?'Editar evento':'Adicionar evento'}</h3><form onSubmit={e=>{e.preventDefault();void write(form.id?'PUT':'POST',form.id,form)}}>
 <fieldset disabled={busy}>
 {!form.id&&<label>Vincular torneio existente<select value={form.tournament_id?'t'+form.tournament_id:form.event_id?'e'+form.event_id:''} onChange={e=>{const val=e.target.value;const t=tournaments.find(x=>'t'+x.id===val);const i=imported.find(x=>'e'+x.id===val);setForm(f=>({...f,tournament_id:t?.id??null,event_id:i?.id??null,name:t?.name??i?.title??f.name,start_date:t?.start_date??f.start_date,end_date:t?.end_date??f.end_date,url:i?.url??f.url}))}}><option value="">Evento novo</option>{tournaments.map(t=><option key={'t'+t.id} value={'t'+t.id}>{t.name}</option>)}{imported.map(t=><option key={'e'+t.id} value={'e'+t.id}>{t.title} (Chess-Results)</option>)}</select></label>}
 <label>Nome<input maxLength={200} required value={form.name} onChange={e=>change('name',e.target.value)}/></label><label>Início<input required readOnly={!!form.tournament_id} type="date" value={form.start_date} onChange={e=>change('start_date',e.target.value)}/></label><label>Fim<input required readOnly={!!form.tournament_id} type="date" value={form.end_date} onChange={e=>change('end_date',e.target.value)}/></label><label>Situação<select value={form.status} onChange={e=>change('status',e.target.value as Entry['status'])}><option value="interested">Interessado</option><option value="registered">Inscrito</option></select></label><label>Local<input value={form.venue} onChange={e=>change('venue',e.target.value)}/></label><label>Link<input type="url" value={form.url} onChange={e=>change('url',e.target.value)}/></label><label>Observações<textarea value={form.notes} onChange={e=>change('notes',e.target.value)}/></label><button disabled={busy||!form.name.trim()}>Salvar na agenda</button></fieldset></form>
 <div role="status">{status}</div>{error&&<p role="alert">{error}</p>}
 {reloadFailed&&<button disabled={busy} onClick={()=>void reloadAgenda()}>Atualizar agenda</button>}</div></div></section>
}
