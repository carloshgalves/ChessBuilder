import {useEffect,useState} from 'react'
import {api} from './api'
import {watchStatsRevision} from './statsRevision'

type Goal={id:number,name:string,system:string,category:string,target:number,baseline:number|null,current:number|null,
 manual_current:number|null,deadline:string|null,tournament_id:number|null,progress:number|null,achieved:boolean,
 account_id:number|null,linked_account_id:number|null,account_username:string|null,rating_source:'platform'|'manual'}
type Tournament={id:number,name:string}
type Account={id:number,source:string,username:string}
const blank=()=>({name:'',system:'chess.com',category:'rapid',target:1900,baseline:'',current:'',deadline:'',
 account_id:'',tournament_id:new URLSearchParams(location.search).get('tournament')||''})
const tracksRating=(system:string,category:string)=>system==='lichess'||system==='chess.com'&&['rapid','blitz','bullet'].includes(category)

export default function Goals(){
 const [goals,setGoals]=useState<Goal[]>([]),[tournaments,setTournaments]=useState<Tournament[]>([])
 const [accounts,setAccounts]=useState<Account[]>([]),[form,setForm]=useState(blank),[editing,setEditing]=useState<number|null>(null)
 const [error,setError]=useState(''),[syncError,setSyncError]=useState(''),[busy,setBusy]=useState(false)

 useEffect(()=>watchStatsRevision(async(_,signal)=>{
  const [g,t,a]=await Promise.all([api<Goal[]>('/goals',{signal,cache:'no-store'}),api<Tournament[]>('/tournaments',{signal}),api<Account[]>('/accounts',{signal})])
  if(signal.aborted)return
  setGoals(g);setTournaments(t);setAccounts(a)
 },setSyncError),[])

 async function act(fn:()=>Promise<void>){
  setBusy(true);setError('')
  try{await fn()}catch(e){setError(String(e))}finally{setBusy(false)}
 }
 function reset(){setEditing(null);setForm(blank())}
 function edit(g:Goal){
  setEditing(g.id)
  setForm({name:g.name,system:g.system,category:g.category,target:g.target,baseline:g.baseline?.toString()||'',
   current:g.manual_current?.toString()||'',deadline:g.deadline||'',tournament_id:g.tournament_id?.toString()||'',
   account_id:g.linked_account_id?.toString()||''})
 }
 const saved=goals.find(g=>g.id===editing)
 const automatic=tracksRating(form.system,form.category)
 const matching=automatic?accounts.filter(account=>account.source===form.system):[]
 const linkedAccount=form.account_id|| (matching.length===1?String(matching[0].id):'')
 const liveRating=saved?.rating_source==='platform'&&saved.system===form.system&&saved.category===form.category
  &&String(saved.linked_account_id)===linkedAccount?saved.current:null

 return <section className="goals-page">
  <h1>Objetivos de treino</h1>
  {(error||syncError)&&<p role="alert" className="error">{error||syncError}</p>}
  {form.tournament_id&&<p><a href={'?page=tournaments&tournament='+form.tournament_id}>← Voltar ao torneio</a></p>}
  <div className="review-grid">
   <div>
    <h2>Suas metas</h2>
    {goals.length?goals.map(g=><article className="panel goal-card" key={g.id}>
     <div className="goal-heading"><div><h3>{g.name}</h3><p>{g.system} · {g.category}{g.deadline?' · até '+g.deadline:''}</p></div>
      <strong>{g.achieved?'Conquistada':g.current===null?'Sem registro':g.current+' / '+g.target}</strong>
     </div>
     {g.progress!==null&&<progress aria-label={'Progresso de '+g.name} value={g.progress} max={1}/>}
     <p>Meta: {g.target} · Início: {g.baseline??'não informado'} · Atual: {g.current??'não informado'}</p>
     {g.account_username&&<p>{g.rating_source==='platform'?'Rating sincronizado de ':'Aguardando rating de '}{g.account_username}</p>}
     {tracksRating(g.system,g.category)&&!g.account_username&&<p>Vincule uma conta para sincronizar o rating.</p>}
     {g.tournament_id&&<p>Torneio: {tournaments.find(t=>t.id===g.tournament_id)?.name||'vinculado'}</p>}
     <button onClick={()=>edit(g)}>Atualizar meta</button>{' '}
     <button disabled={busy} onClick={()=>{
      if(window.confirm('Excluir esta meta?'))void act(async()=>{
       await api('/goals/'+g.id,{method:'DELETE'})
       setGoals(previous=>previous.filter(goal=>goal.id!==g.id))
       if(editing===g.id)reset()
      })
     }}>Excluir</button>
    </article>):<p>Você ainda não tem metas.</p>}
   </div>
   <form className="panel goal-form" onSubmit={e=>{
    e.preventDefault()
    void act(async()=>{
     const goal=await api<Goal>('/goals'+(editing?'/'+editing:''),{
      method:editing?'PUT':'POST',
      body:JSON.stringify({...form,baseline:form.baseline?Number(form.baseline):null,current:form.current?Number(form.current):null,
       deadline:form.deadline||null,tournament_id:form.tournament_id?Number(form.tournament_id):null,account_id:automatic&&linkedAccount?Number(linkedAccount):null}),
     })
     setGoals(previous=>[goal,...previous.filter(g=>g.id!==goal.id)].sort((a,b)=>b.id-a.id))
     reset()
    })
   }}>
    <h2>{editing?'Editar meta':'Criar objetivo'}</h2>
    <label>Nome da meta<input required maxLength={120} value={form.name} onChange={e=>setForm({...form,name:e.target.value})} placeholder="Ex.: Rumo aos 1900"/></label>
    <div className="goal-fields">
     <label>Sistema<select value={form.system} onChange={e=>setForm({...form,system:e.target.value,account_id:''})}>
      <option value="chess.com">Chess.com</option><option value="lichess">Lichess</option><option value="fide">FIDE</option><option value="cbx">CBX</option><option value="other">Outro</option>
     </select></label>
     <label>Modalidade<select value={form.category} onChange={e=>setForm({...form,category:e.target.value})}>
      <option value="rapid">Rápido</option><option value="blitz">Blitz</option><option value="bullet">Bullet</option><option value="classical">Clássico</option><option value="puzzles">Exercícios</option>
     </select></label>
     {automatic&&matching.length>0&&<label>Conta sincronizada<select value={linkedAccount} onChange={e=>setForm({...form,account_id:e.target.value})}>
      {matching.length>1&&<option value="">Selecione uma conta</option>}
      {matching.map(a=><option key={a.id} value={a.id}>{a.username}</option>)}
     </select></label>}
     {automatic&&!matching.length&&<p><a href="?page=import">Conectar uma conta para sincronizar o rating</a></p>}
     <label>Rating desejado<input type="number" required min="1" max="4000" value={form.target} onChange={e=>setForm({...form,target:+e.target.value})}/></label>
     <label>Rating inicial (opcional)<input type="number" min="1" max="4000" value={form.baseline} onChange={e=>setForm({...form,baseline:e.target.value})}/></label>
     {liveRating!==null?<label>Rating atual (sincronizado)<input value={liveRating} readOnly/></label>:
      <label>Rating atual (opcional)<input type="number" min="1" max="4000" value={form.current} onChange={e=>setForm({...form,current:e.target.value})}/></label>}
     <label>Prazo (opcional)<input type="date" value={form.deadline} onChange={e=>setForm({...form,deadline:e.target.value})}/></label>
    </div>
    <label>Torneio vinculado (opcional)<select value={form.tournament_id} onChange={e=>setForm({...form,tournament_id:e.target.value})}>
     <option value="">Nenhum</option>{tournaments.map(t=><option key={t.id} value={t.id}>{t.name}</option>)}
    </select></label>
    <button className="primary-action" disabled={busy}>{editing?'Salvar alterações':'Criar meta'}</button>
    {editing&&<button type="button" onClick={reset}>Cancelar</button>}
   </form>
  </div>
 </section>
}
