import {useRef,useState} from 'react'
import PuzzleSession,{type Tactic} from './PuzzleSession'
import {api} from './api'
import {ThemeOptions,useThemeCatalog} from './studyThemes'
import PersonalTrainingHelp from './PersonalTrainingHelp'
import {personalTactics,type PersonalObjective} from './personalTactics'

type Generation={added:number,games_scanned:number,next_offset:number|null}
const origins=[['personal','Minhas partidas'],['historical','Grandes mestres'],['lichess','Lichess'],['book','Livros']] as const
type Origin=(typeof origins)[number][0]
type Selection={
 sources:Origin[],theme:string,start:string|null,end:string|null,phase_name:string,
 difficulty:'easy'|'normal'|'hard',personal_objective?:PersonalObjective,
}
type Sequence={query:Selection,current:Tactic,seen:number[],attemptId?:number}
const sequenceKey='cb.training.personal-sequence.v1'
function savedSequence():Sequence|undefined{
 try{
  const saved=JSON.parse(localStorage.getItem(sequenceKey)??'null') as Sequence|null
  if(saved?.query.sources.includes('personal')&&saved.seen.at(-1)===saved.current.id)return saved
 }catch{}
}
const phases=[['opening','Abertura'],['middlegame','Meio-jogo'],['endgame','Final']]

export default function Training(){
 const {catalog,catalogError}=useThemeCatalog()
 const groups=Object.fromEntries((catalog?.tactical_groups??[]).map(key=>[key,catalog?.groups[key]??{}]))
 const [saved,setSaved]=useState(savedSequence)
 const [theme,setTheme]=useState(saved?.query.theme??'')
 const [phase,setPhase]=useState(()=>{
  if(saved)return saved.query.phase_name
  const value=new URLSearchParams(location.search).get('phase')
  return phases.some(([key])=>key===value)?value!:''
 })
 const [difficulty,setDifficulty]=useState<Selection['difficulty']>(()=>saved?.query.difficulty??({
  easy:'easy',normal:'normal',hard:'hard',
 } as const)[localStorage.getItem('cb.training.difficulty') as 'easy'|'normal'|'hard']??'normal')
 const [sequence,setSequence]=useState<Sequence>()
 const [sources,setSources]=useState<Origin[]>(saved?.query.sources??[])
 const [personalObjective,setPersonalObjective]=useState<PersonalObjective>(saved?.query.personal_objective??'correction')
 const hasPersonal=sources.includes('personal')
 const [start,setStart]=useState(saved?.query.start??''),[end,setEnd]=useState(saved?.query.end??'')
 const [csv,setCsv]=useState('')
 const [action,setAction]=useState<{area:'session'|'library',pending:boolean}>({area:'session',pending:false})
 const busy=action.pending
 const [personalEmpty,setPersonalEmpty]=useState(false)
 const [error,setError]=useState(''),[message,setMessage]=useState(''),[personalOffset,setPersonalOffset]=useState(0),[masterOffset,setMasterOffset]=useState(0)
 const [ids,setIds]=useState<number[]>(()=>{const id=Number(new URLSearchParams(location.search).get('exercise'));return id>0?[id]:[]})
 const [context]=useState(()=>{
  const q=new URLSearchParams(location.search)
  return {mode:q.has('cycle')?'cycle' as const:q.has('session')?'session' as const:'free' as const,id:Number(q.get('cycle')||q.get('session'))||undefined}
 })
 const lock=useRef(false)
 const post=<T,>(path:string,body:object)=>api<T>('/training'+path,{method:'POST',body:JSON.stringify(body)})

 async function act(fn:()=>Promise<void>,area:'session'|'library'){
  if(lock.current)return
  lock.current=true;setAction({area,pending:true});setError('');setMessage('');setPersonalEmpty(false)
  try{await fn()}catch(e){setError(String(e))}finally{lock.current=false;setAction({area,pending:false})}
 }
 async function open(){
  if(!sources.length)return
  const query:Selection={sources,theme,start:start||null,end:end||null,phase_name:phase,difficulty,
   personal_objective:hasPersonal?personalObjective:undefined}
  const first=await post<Tactic|null>('/tactics/next',{...query,seen:[]})
  if(!first){
   setMessage('Nenhuma posição compatível. Gere exercícios ou ajuste os filtros.')
   setPersonalEmpty(hasPersonal)
   return
  }
  resume({query,current:first,seen:[first.id]})
 }
 function resume(next:Sequence){
  if(next.query.sources.includes('personal'))localStorage.setItem(sequenceKey,JSON.stringify(next))
  setSequence(next)
  setIds([next.current.id])
 }
 function close(){
  if(sequence?.query.sources.includes('personal')){
   localStorage.removeItem(sequenceKey)
   setSaved(undefined)
  }
  setSequence(undefined);setIds([])
  if(context.mode!=='free'){location.assign(context.mode==='cycle'?'?cycle='+context.id:'?coach='+context.id);return}
  if(new URLSearchParams(location.search).has('exercise'))history.replaceState(history.state,'',location.pathname+'?page=training')
 }
 async function generate(s:'personal'|'historical'){
  const r=await post<Generation>(s==='personal'?'/generate':'/generate-masters',s==='personal'?{start:start||null,end:end||null,offset:personalOffset}:{offset:masterOffset})
  if(s==='personal')setPersonalOffset(r.next_offset??0);else setMasterOffset(r.next_offset??0)
  setPersonalEmpty(s==='personal'&&r.added===0)
  setMessage(r.added+' novos exercícios · '+r.games_scanned+' partidas examinadas'+(r.next_offset!==null?' · há mais partidas no próximo lote':''))
 }
 const continuous=sequence&&{
  first:sequence.current,
  seen:sequence.seen,
  attemptId:sequence.attemptId,
  next:(seen:number[],after:number)=>post<Tactic|null>('/tactics/next',{...sequence.query,seen,after}),
  checkpoint:sequence.query.sources.includes('personal')
   ? (current:Tactic,seen:number[],attemptId:number)=>
      localStorage.setItem(sequenceKey,JSON.stringify({query:sequence.query,current,seen,attemptId}))
   : undefined,
 }
 if(ids.length)return <PuzzleSession ids={ids} continuous={continuous} mode={context.mode} contextId={context.id}
  exitLabel={continuous?'Encerrar treino':'Voltar'} onExit={close}
  onDone={()=>{close();setMessage(continuous?'Você percorreu todas as posições disponíveis para estes filtros.':'Sessão concluída.')}}/>

 if(saved&&context.mode==='free')return <section className="training-home">
  <h1>Táticas</h1>
  <div className="panel">
   <h2>Treino em andamento</h2>
   <p>{personalTactics[saved.query.personal_objective??'correction'].label} · Exercício {saved.seen.length}</p>
   <button type="button" className="primary-action" onClick={()=>resume(saved)}>Retomar treino</button>
  </div>
 </section>

 const feedback=<>
  {error&&<p role="alert">{error}</p>}
  {message&&<p role="status">{message}</p>}
  {personalEmpty&&<>
   {action.area==='session'&&<button type="button" disabled={busy}
    onClick={()=>void act(()=>generate('personal'),'session')}>Gerar das minhas partidas</button>}
   <PersonalTrainingHelp/>
  </>}
 </>

 return <section className="training-home">
  <div className="training-heading"><h1>Táticas</h1></div>
  <form className="panel tactics-setup" onSubmit={e=>{e.preventDefault();void act(open,'session')}}>
   <h2>Configurar sessão</h2>
   <fieldset className="tactics-origins" aria-describedby="tactics-origin-help" disabled={busy}>
    <legend>Origem dos exercícios</legend>
    <p id="tactics-origin-help">Marque uma ou mais origens para iniciar.</p>
    <div className="tactics-origin-options">
     {origins.map(([key,label])=><label className="checkbox-option" key={key}>
      <input type="checkbox" checked={sources.includes(key)} onChange={e=>{
       const checked=e.target.checked
       setSources(current=>checked?[...current,key]:current.filter(value=>value!==key))
      }}/>
      <span>{label}</span>
     </label>)}
    </div>
   </fieldset>
   {hasPersonal&&<>
    <div className="tactics-filters">
     <label>Objetivo nas minhas partidas<select value={personalObjective} disabled={busy} aria-describedby="tactics-personal-help"
      onChange={e=>setPersonalObjective(e.target.value as PersonalObjective)}>
      <option value="correction">{personalTactics.correction.label}</option>
      <option value="refutation">{personalTactics.refutation.label}</option>
     </select></label>
    </div>
    <p id="tactics-personal-help">{personalTactics[personalObjective].description} Este objetivo se aplica somente às suas partidas.</p>
   </>}
   <div className="tactics-filters">
    <label>Tema do exercício<select value={theme} onChange={e=>setTheme(e.target.value)}><option value="">Todos os temas</option><ThemeOptions groups={groups}/></select></label>
    <label>Fase da partida<select value={phase} onChange={e=>{
     const value=e.target.value
     const params=new URLSearchParams({page:'training'})
     if(value)params.set('phase',value)
     history.replaceState(history.state,'','?'+params)
     setPhase(value)
    }}><option value="">Todas as fases</option>{phases.map(([key,label])=><option key={key} value={key}>{label}</option>)}</select></label>
    <label>Dificuldade<select value={difficulty} onChange={e=>{
     const value=e.target.value as typeof difficulty
     setDifficulty(value)
     localStorage.setItem('cb.training.difficulty',value)
    }}>
     <option value="easy">Acessível</option><option value="normal">Equilibrada</option><option value="hard">Desafiadora</option>
    </select></label>
   </div>
   <details className="tactics-dates"><summary>Filtrar por data</summary><div className="tactics-filters">
    <label>De<input type="date" value={start} onChange={e=>{setStart(e.target.value);setPersonalOffset(0)}}/></label>
    <label>Até<input type="date" value={end} onChange={e=>{setEnd(e.target.value);setPersonalOffset(0)}}/></label>
   </div></details>
   <div className="tactics-start">
    <button type="submit" className="primary-action" disabled={busy||!sources.length}>Iniciar sessão</button>
    {action.area==='session'&&feedback}
   </div>
  </form>
  {catalogError&&<p role="alert">{catalogError}</p>}
  <details className="panel tactics-library">
   <summary>Gerar e importar exercícios</summary>
   <div className="tactics-generate">
    <button type="button" disabled={busy} onClick={()=>void act(()=>generate('personal'),'library')}>Gerar das minhas partidas</button>
    <button type="button" disabled={busy} onClick={()=>void act(()=>generate('historical'),'library')}>Gerar de grandes mestres</button>
   </div>
   <div className="tactics-import">
    <label>CSV Lichess<input type="file" accept=".csv" onChange={async e=>{const f=e.target.files?.[0];if(f)setCsv(await f.text())}}/></label>
    <button type="button" disabled={busy||!csv} onClick={()=>void act(async()=>{
     const r=await post<{added:number,invalid:number}>('/puzzles/import',{csv_text:csv})
     setMessage(r.added+' importados · '+r.invalid+' inválidos')
    },'library')}>Importar CSV</button>
   </div>
   {action.area==='library'&&feedback}
  </details>
 </section>
}
