import {useEffect,useState} from 'react'
import {api} from './api'
import {phaseLabel,speedLabel} from './studyThemes'

type Preferences={mode:'daily'|'custom',daily_minutes:number,weekdays:number[],timezone:string,level:'beginner'|'intermediate'|'advanced'|'master',speed:'rapid'|'blitz'|'both',recent_games:number,rating:number|null}
type Domain='tactics'|'endgames'|'strategy'|'openings'|'models'
type Focus={theme?:string,phase?:string,opening?:string,color?:string,errors?:number}
type Block={domain:Domain,label:string,minutes:number,activity:string,method:string,link:string|null,focus:Focus|null}
type CurriculumDay={day:string,minutes:number,rest:boolean,focus:string,goal:string,method:string,instructions:string,theme:string|null,phase:string|null,speed:string,blocks:Block[],exercise_minutes:number}
type DomainEvidence={moves:number,errors:number,error_games:number,lost_points:number,loss_share:number|null}
type Profile={rating:{value:number,source:'manual'|'games'|'level',samples:number},band:{key:string,label:string,rationale:string},level:Preferences['level'],shares:Record<Domain,number>,base_shares:Record<Domain,number>,evidence_weight:number,strengths:Domain[],weaknesses:Domain[],domains:Record<Exclude<Domain,'models'>,DomainEvidence>}
type Source={author:string,work:string,used_for:string}
type Curriculum={preferences:Preferences,today:string,days:CurriculumDay[],weekly_minutes:number,priorities:{theme:string,phase:string,speed:string,opportunities:number,confidence:string}[],coverage:{personal_games:number,analysed_games:number},checkpoints:{horizon:string,instructions:string}[],profile:Profile,sources:Source[]}
const weekdays=['Segunda-feira','Terça-feira','Quarta-feira','Quinta-feira','Sexta-feira','Sábado','Domingo']
const methods:Record<string,string>={deliberate:'Prática deliberada',review:'Revisão espaçada',mixed:'Prática variada'}
const levels:Record<Preferences['level'],string>={beginner:'Iniciante',intermediate:'Intermediário',advanced:'Avançado',master:'Mestre / grande-mestre'}
const horizons:Record<string,string>={daily:'Diário',weekly:'Semanal',monthly:'Mensal',long_term:'Longo prazo'}
const domains:Domain[]=['tactics','endgames','strategy','openings','models']
const domainLabels:Record<Domain,string>={tactics:'Tática e cálculo',endgames:'Finais',strategy:'Estratégia',openings:'Aberturas',models:'Partidas modelo'}
const ratingSources={manual:'informado por você',games:'mediana das partidas recentes',level:'estimado pelo nível de estudo'}
const percent=(value:number)=>Math.round(value*100)+'%'
function focusText(focus:Focus|null,label:(theme:string)=>string){
 if(!focus)return ''
 if(focus.opening)return focus.opening+' com '+(focus.color==='white'?'Brancas':'Pretas')+' · '+focus.errors+' erros críticos'
 return focus.theme?label(focus.theme)+(focus.phase?' · '+phaseLabel(focus.phase):''):''
}

function PedagogyProfile({profile}:{profile:Profile}){
 const names=(list:Domain[])=>list.map(d=>domainLabels[d]).join(', ')
 return <div className="coach-profile" aria-label="Perfil pedagógico">
  <h3>Fase {profile.band.label} · rating {profile.rating.value}</h3>
  <p className="muted">Rating {ratingSources[profile.rating.source]}{profile.rating.samples?' ('+profile.rating.samples+' partidas)':''}. Nível dos exercícios: {levels[profile.level]}.</p>
  <p>{profile.band.rationale}</p>
  <p>{profile.evidence_weight?`${percent(profile.evidence_weight)} da distribuição segue onde você perde pontos nas partidas analisadas; o restante segue a fase de rating.`:'Ainda não há erros críticos suficientes nas partidas analisadas. A distribuição segue a fase de rating.'}</p>
  {!!profile.weaknesses.length&&<p><strong>Deficiências:</strong> {names(profile.weaknesses)} recebem mais tempo (até o dobro da base).</p>}
  {!!profile.strengths.length&&<p><strong>Pontos fortes:</strong> {names(profile.strengths)} ficam em manutenção (no mínimo metade da base).</p>}
  <table className="coach-shares"><thead><tr><th scope="col">Área</th><th scope="col">Tempo</th><th scope="col">Base da fase</th><th scope="col">Erros críticos</th><th scope="col">Pontos perdidos</th></tr></thead><tbody>{domains.map(d=>{const e=d==='models'?null:profile.domains[d];return <tr key={d}>
   <th scope="row">{domainLabels[d]}</th>
   <td><span className="coach-share-bar" style={{inlineSize:Math.round(profile.shares[d]*150)+'px'}} aria-hidden="true"/>{percent(profile.shares[d])}</td>
   <td>{percent(profile.base_shares[d])}</td>
   <td>{e?e.errors+' em '+e.moves+' lances':'—'}</td>
   <td>{e?.loss_share!=null?percent(e.loss_share):'—'}</td>
  </tr>})}</tbody></table>
  <p className="muted">Erros de finais contam pela fase; nas demais fases, motivos táticos perdidos ou aproveitados contam como tática, erros de abertura sem motivo tático contam como aberturas e erros de meio-jogo sem motivo tático contam como estratégia.</p>
 </div>
}

function DayBlocks({blocks,label,today,exerciseLabel,start,busy}:{blocks:Block[],label:(theme:string)=>string,today:boolean,exerciseLabel:string,start:()=>void,busy:boolean}){
 return <ol className="coach-blocks">{blocks.map(block=>{const focus=focusText(block.focus,label);return <li key={block.domain}>
  <div className="coach-calendar-title"><strong>{block.label}</strong><span>{block.minutes} min</span></div>
  {focus&&<small>Foco: {focus}</small>}
  <p>{block.activity}</p>
  {today&&<><p className="muted">{block.method}</p>{block.link?<button onClick={()=>location.assign(block.link!)}>Abrir {block.label}</button>:<button disabled={busy} onClick={start}>{exerciseLabel}</button>}</>}
 </li>})}</ol>
}

const dayLabel=(day:string)=>new Intl.DateTimeFormat('pt-BR',{weekday:'short',day:'numeric',month:'short',timeZone:'UTC'}).format(new Date(day+'T12:00:00Z'))

export default function CoachCurriculum({label,onSession,sessionBusy}:{label:(theme:string)=>string,onSession:(id:number)=>Promise<void>,sessionBusy:boolean}){
 const [preferences,setPreferences]=useState<Preferences>()
 const [curriculum,setCurriculum]=useState<Curriculum>()
 const [prepared,setPrepared]=useState<'ready'|'empty'>()
 const [weeks,setWeeks]=useState(1),[dirty,setDirty]=useState(false),[busy,setBusy]=useState(false),[error,setError]=useState(''),[notice,setNotice]=useState('')
 useEffect(()=>{let live=true;api<Preferences>('/coach/preferences').then(p=>{if(live)setPreferences(p)}).catch(e=>{if(live)setError(String(e))});return()=>{live=false}},[])
 useEffect(()=>{let live=true;setCurriculum(undefined);api<Curriculum>('/coach/curriculum?weeks='+weeks).then(c=>{if(live)setCurriculum(c)}).catch(e=>{if(live)setError(String(e))});return()=>{live=false}},[weeks])
 function update(patch:Partial<Preferences>){setPreferences(p=>p?{...p,...patch}:p);setDirty(true);setNotice('');setPrepared(undefined)}
 async function save(event:React.FormEvent){
  event.preventDefault();if(!preferences||busy)return
  setBusy(true);setError('');setNotice('')
  try{const saved=await api<Preferences>('/coach/preferences',{method:'PUT',body:JSON.stringify(preferences)});setPreferences(saved);setDirty(false);setCurriculum(await api<Curriculum>('/coach/curriculum?weeks='+weeks));setNotice('Disponibilidade salva. Plano recalculado.')}
  catch(e){setError(String(e))}finally{setBusy(false)}
 }
 async function start(day:string){
  if(busy||dirty||sessionBusy)return
  setBusy(true);setError('');setNotice('');setPrepared(undefined)
  try{const session=await api<{id:number,items:unknown[]}>('/coach/curriculum/start',{method:'POST',body:JSON.stringify({day})});await onSession(session.id);setPrepared(session.items.length?'ready':'empty')}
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
     <label>Rating atual (opcional)<input type="number" min={400} max={3200} placeholder="Automático" value={preferences.rating??''} onChange={e=>update({rating:e.target.value?Number(e.target.value):null})}/></label>
     <label>Nível de estudo<select value={preferences.level} onChange={e=>update({level:e.target.value as Preferences['level']})}>{Object.entries(levels).map(([value,name])=><option key={value} value={value}>{name}</option>)}</select></label>
     <label>Partidas para o ciclo<select value={preferences.speed} onChange={e=>update({speed:e.target.value as Preferences['speed']})}><option value="both">Rápido e Blitz</option><option value="rapid">Rápido</option><option value="blitz">Blitz</option></select></label>
     <label>Amostra recente<input type="number" min={5} max={200} required value={preferences.recent_games} onChange={e=>update({recent_games:Number(e.target.value)})}/></label>
    </div>
    {preferences.mode==='custom'&&<div className="coach-week-inputs">{weekdays.map((name,index)=><label key={name}>{name}<input aria-label={name} type="number" min={0} max={180} required value={preferences.weekdays[index]} onChange={e=>update({weekdays:preferences.weekdays.map((v,i)=>i===index?Number(e.target.value):v)})}/><small>min</small></label>)}</div>}
    <p className="muted">Use 0 para descanso ou de 5 a 180 minutos para treinar. Sem rating informado, o treinador usa a mediana do seu rating nas partidas recentes; o nível de estudo vale só sem partidas. As faixas seguem a escala da plataforma.</p>
    <div className="toolbar"><label>Fuso horário<input required value={preferences.timezone} onChange={e=>update({timezone:e.target.value})}/></label><button type="button" onClick={()=>update({timezone:Intl.DateTimeFormat().resolvedOptions().timeZone})}>Usar fuso deste dispositivo</button><button className="primary-action" type="submit">Salvar disponibilidade</button></div>
   </fieldset>
  </form>:<p>Carregando disponibilidade…</p>}
  {notice&&<p role="status">{notice}</p>}
  {prepared==='ready'&&<p role="status">Sessão pronta. <a href="#coach-session">Ir para o treino preparado</a></p>}
  {prepared==='empty'&&<p role="status">Ainda não há exercícios para esta sessão. <a href="?page=analysis">Analise suas partidas</a> ou <a href="?page=training">acesse o acervo de exercícios</a>.</p>}
  {dirty&&<p role="status">Salve as alterações para atualizar o ciclo e iniciar o treino.</p>}
  <div className="toolbar"><h3>Ciclo de estudo</h3><label>Visualizar ciclo<select value={weeks} disabled={busy} onChange={e=>setWeeks(Number(e.target.value))}><option value={1}>Uma semana</option><option value={4}>Quatro semanas</option></select></label></div>
  {curriculum?<>
   <p>{curriculum.weekly_minutes} min por semana · {curriculum.coverage.analysed_games} de {curriculum.coverage.personal_games} partidas recentes analisadas.</p>
   {!curriculum.coverage.analysed_games&&<p>Sem partidas analisadas neste recorte. O ciclo começa com fundamentos; analise suas partidas para personalizar os temas.</p>}
   <PedagogyProfile profile={curriculum.profile}/>
   {!!curriculum.priorities.length&&<p>Temas observados: {curriculum.priorities.slice(0,3).map(p=>label(p.theme)+' ('+p.opportunities+' oportunidades · '+speedLabel(p.speed)+')').join('; ')}.</p>}
   <ol className="coach-calendar">{curriculum.days.map(day=><li key={day.day} className={day.rest?'coach-rest':''} aria-current={day.day===curriculum.today?'date':undefined}>
    <div className="coach-calendar-title"><strong><time dateTime={day.day}>{dayLabel(day.day)}</time>{day.day===curriculum.today?' · Hoje':''}</strong><span>{day.rest?'Descanso':day.minutes+' min'}</span></div>
    {!day.rest&&<><h4>{day.focus}</h4>{day.exercise_minutes>0&&<small>Tática: {methods[day.method]??day.method}{day.theme?' · '+label(day.theme):''}{day.phase?' · '+phaseLabel(day.phase):''}</small>}<DayBlocks blocks={day.blocks} label={label} today={day.day===curriculum.today} busy={busy||dirty||sessionBusy} exerciseLabel="Preparar treino de hoje" start={()=>void start(day.day)}/>{day.day!==curriculum.today&&<small>Previsão · recalibrada no dia do treino</small>}</>}
   </li>)}</ol>
   <details><summary>Como acompanhar a evolução</summary><p>Acertos nos exercícios, retenção e aplicação em partidas são medidas distintas. A comparação depende do número de oportunidades e de partidas, sem garantir ganho de rating.</p>{curriculum.checkpoints.map((point,index)=><p key={index}><strong>{horizons[point.horizon]??point.horizon}</strong> · {point.instructions}</p>)}</details>
   <details><summary>Fundamentos pedagógicos</summary><p>A distribuição por fase de rating sintetiza métodos de treinadores; os percentuais são uma heurística do produto, não uma prescrição publicada por eles.</p><ul>{curriculum.sources.map(source=><li key={source.work}><strong>{source.author}</strong>, <cite>{source.work}</cite>: {source.used_for}</li>)}</ul></details>
  </>:<p>Preparando ciclo…</p>}
 </section>
}
