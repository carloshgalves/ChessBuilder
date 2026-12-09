import {useEffect,useState} from 'react'
import {api} from './api'
import {phaseLabel,speedLabel} from './studyThemes'

type Preferences={mode:'daily'|'custom',daily_minutes:number,weekdays:number[],timezone:string,level:'beginner'|'intermediate'|'advanced'|'master',speed:'rapid'|'blitz'|'both',recent_games:number}
type CurriculumDay={day:string,minutes:number,rest:boolean,focus:string,goal:string,method:string,instructions:string,theme:string|null,phase:string|null,speed:string}
type Curriculum={preferences:Preferences,today:string,days:CurriculumDay[],weekly_minutes:number,priorities:{theme:string,phase:string,speed:string,opportunities:number,confidence:string}[],coverage:{personal_games:number,analysed_games:number},checkpoints:{horizon:string,instructions:string}[]}
const weekdays=['Segunda-feira','Terça-feira','Quarta-feira','Quinta-feira','Sexta-feira','Sábado','Domingo']
const methods:Record<string,string>={deliberate:'Prática deliberada',review:'Revisão espaçada',mixed:'Prática variada'}
const levels:Record<Preferences['level'],string>={beginner:'Iniciante',intermediate:'Intermediário',advanced:'Avançado',master:'Mestre / grande-mestre'}
const horizons:Record<string,string>={daily:'Diário',weekly:'Semanal',monthly:'Mensal',long_term:'Longo prazo'}
const dayLabel=(day:string)=>new Intl.DateTimeFormat('pt-BR',{weekday:'short',day:'numeric',month:'short',timeZone:'UTC'}).format(new Date(day+'T12:00:00Z'))

export default function CoachCurriculum({label,onSession}:{label:(theme:string)=>string,onSession:(id:number)=>Promise<void>}){
 const [preferences,setPreferences]=useState<Preferences>()
 const [curriculum,setCurriculum]=useState<Curriculum>()
 const [weeks,setWeeks]=useState(1),[dirty,setDirty]=useState(false),[busy,setBusy]=useState(false),[error,setError]=useState(''),[notice,setNotice]=useState('')
 useEffect(()=>{let live=true;api<Preferences>('/coach/preferences').then(p=>{if(live)setPreferences(p)}).catch(e=>{if(live)setError(String(e))});return()=>{live=false}},[])
 useEffect(()=>{let live=true;setCurriculum(undefined);api<Curriculum>('/coach/curriculum?weeks='+weeks).then(c=>{if(live)setCurriculum(c)}).catch(e=>{if(live)setError(String(e))});return()=>{live=false}},[weeks])
 function update(patch:Partial<Preferences>){setPreferences(p=>p?{...p,...patch}:p);setDirty(true);setNotice('')}
 async function save(event:React.FormEvent){
  event.preventDefault();if(!preferences||busy)return
  setBusy(true);setError('');setNotice('')
  try{const saved=await api<Preferences>('/coach/preferences',{method:'PUT',body:JSON.stringify(preferences)});setPreferences(saved);setDirty(false);setCurriculum(await api<Curriculum>('/coach/curriculum?weeks='+weeks));setNotice('Disponibilidade salva. Plano recalculado.')}
  catch(e){setError(String(e))}finally{setBusy(false)}
 }
 async function start(day:string){
  if(busy||dirty)return
  setBusy(true);setError('')
  try{const session=await api<{id:number,items:unknown[]}>('/coach/curriculum/start',{method:'POST',body:JSON.stringify({day})});await onSession(session.id);setNotice(session.items.length?'Sessão pronta no Plano de hoje, abaixo.':'Ainda não há exercícios disponíveis para esta sessão. Analise partidas ou importe exercícios para os temas recomendados.')}
  catch(e){setError(String(e))}finally{setBusy(false)}
 }
 return <section className="panel coach-curriculum" aria-label="Plano adaptativo">
  <h2>Seu ritmo de treinamento</h2>
  <p>Defina o tempo disponível e acompanhe um ciclo de prática, revisão e aplicação nas partidas.</p>
  {error&&<p role="alert" className="error">{error}</p>}
  {preferences?<form onSubmit={event=>void save(event)}>
   <fieldset disabled={busy}><legend>Disponibilidade e perfil</legend>
    <div className="toolbar">
     <label>Distribuição do tempo<select value={preferences.mode} onChange={e=>update({mode:e.target.value as Preferences['mode']})}><option value="daily">Mesmo tempo todos os dias</option><option value="custom">Personalizar cada dia</option></select></label>
     {preferences.mode==='daily'&&<label>Tempo diário (min)<input type="number" min={0} max={180} required value={preferences.daily_minutes} onChange={e=>update({daily_minutes:Number(e.target.value)})}/></label>}
     <label>Nível de estudo<select value={preferences.level} onChange={e=>update({level:e.target.value as Preferences['level']})}>{Object.entries(levels).map(([value,name])=><option key={value} value={value}>{name}</option>)}</select></label>
     <label>Partidas para o ciclo<select value={preferences.speed} onChange={e=>update({speed:e.target.value as Preferences['speed']})}><option value="both">Rápido e Blitz</option><option value="rapid">Rápido</option><option value="blitz">Blitz</option></select></label>
     <label>Amostra recente<input type="number" min={5} max={200} required value={preferences.recent_games} onChange={e=>update({recent_games:Number(e.target.value)})}/></label>
    </div>
    {preferences.mode==='custom'&&<div className="coach-week-inputs">{weekdays.map((name,index)=><label key={name}>{name}<input aria-label={name} type="number" min={0} max={180} required value={preferences.weekdays[index]} onChange={e=>update({weekdays:preferences.weekdays.map((v,i)=>i===index?Number(e.target.value):v)})}/><small>min</small></label>)}</div>}
    <p className="muted">Use 0 para descanso ou de 5 a 180 minutos para treinar. O nível orienta o método; os resultados dos exercícios calibram a dificuldade.</p>
    <div className="toolbar"><label>Fuso horário<input required value={preferences.timezone} onChange={e=>update({timezone:e.target.value})}/></label><button type="button" onClick={()=>update({timezone:Intl.DateTimeFormat().resolvedOptions().timeZone})}>Usar fuso deste dispositivo</button><button className="primary-action" type="submit">Salvar disponibilidade</button></div>
   </fieldset>
  </form>:<p>Carregando disponibilidade…</p>}
  {notice&&<p role="status">{notice}</p>}
  {dirty&&<p role="status">Salve as alterações para atualizar o ciclo e iniciar o treino.</p>}
  <div className="toolbar"><h3>Ciclo de estudo</h3><label>Visualizar ciclo<select value={weeks} disabled={busy} onChange={e=>setWeeks(Number(e.target.value))}><option value={1}>Uma semana</option><option value={4}>Quatro semanas</option></select></label></div>
  {curriculum?<>
   <p>{curriculum.weekly_minutes} min por semana · {curriculum.coverage.analysed_games} de {curriculum.coverage.personal_games} partidas recentes analisadas.</p>
   {!curriculum.coverage.analysed_games&&<p>Sem partidas analisadas neste recorte. O ciclo começa com fundamentos; analise suas partidas para personalizar os temas.</p>}
   {!!curriculum.priorities.length&&<p>Temas observados: {curriculum.priorities.slice(0,3).map(p=>label(p.theme)+' ('+p.opportunities+' oportunidades · '+speedLabel(p.speed)+')').join('; ')}.</p>}
   <ol className="coach-calendar">{curriculum.days.map(day=><li key={day.day} className={day.rest?'coach-rest':''} aria-current={day.day===curriculum.today?'date':undefined}>
    <div className="coach-calendar-title"><strong><time dateTime={day.day}>{dayLabel(day.day)}</time>{day.day===curriculum.today?' · Hoje':''}</strong><span>{day.rest?'Descanso':day.minutes+' min'}</span></div>
    {!day.rest&&<><h4>{day.theme?label(day.theme):day.focus}</h4><small>{methods[day.method]??day.method}{day.phase?' · '+phaseLabel(day.phase):''}</small><p>{day.instructions}</p>{day.day===curriculum.today?<button disabled={busy||dirty} onClick={()=>void start(day.day)}>Preparar treino de hoje</button>:<small>Previsão · recalibrada no dia do treino</small>}</>}
   </li>)}</ol>
   <details><summary>Como acompanhar a evolução</summary><p>Acertos nos exercícios, retenção e aplicação em partidas são medidas distintas. A comparação depende do número de oportunidades e de partidas, sem garantir ganho de rating.</p>{curriculum.checkpoints.map((point,index)=><p key={index}><strong>{horizons[point.horizon]??point.horizon}</strong> · {point.instructions}</p>)}</details>
  </>:<p>Preparando ciclo…</p>}
 </section>
}
