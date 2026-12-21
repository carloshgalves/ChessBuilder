import {useEffect,useRef,useState} from 'react'
import {api} from './api'
import {personalTactics} from './personalTactics'
import CoachPositions from './CoachPositions'
import CoachCurriculum from './CoachCurriculum'
import PerformanceTimeline,{ResultsBar} from './PerformanceTimeline'
import type {ObservedPosition} from './CoachPositions'
import PuzzleSession from './PuzzleSession'
import {phaseLabel,sourceLabel,speedLabel,themeLabels,useThemeCatalog} from './studyThemes'
import './coach.css'
type CentipawnLoss={mean_loss_cp?:number|null,cp_loss_samples?:number}
type Competence=CentipawnLoss&{theme:string,phase:string,speed:string,opportunities:number,failures:number,successes?:number,failure_rate:number,interval:[number,number],confidence:string,examples:{game_id:number,ply:number}[],positions?:ObservedPosition[]}
type ErrorGroup={role:'own'|'opponent',theme:string,phase:string,speed:string,punished:number,unpunished:number,unknown:number,positions:ObservedPosition[]}
type ThemeLabel=(value:string)=>string
type Comparison={competencies:Competence[],strengths:Competence[],weaknesses:Competence[],
  phases:(CentipawnLoss&{phase:string,speed:string,analysed:number})[],
  changes:{theme:string,phase:string,speed:string,current_n:number,previous_n:number,current_rate?:number,previous_rate?:number,failure_rate_change:number}[]}
type Report=Comparison&{coverage:{personal_games:number,analysed_games:number,own_plies:number,analysed_plies:number,witnessed_plies:number},
  opponents?:Comparison,error_groups?:ErrorGroup[],
  transfer:{theme:string,phase:string,speed:string,before_n:number,after_n:number,before_rate:number,after_rate:number,confidence:string,evidence?:'insufficient'|'improving'|'worsening'|'inconclusive',before_games?:number,after_games?:number,before_interval?:[number,number],after_interval?:[number,number]}[]}
type Session={id:number,day?:string,completed_at:string|null,completed_items:number,retired_items:number,plan:{goal?:string,minutes?:number,practice_mode?:string,scope?:{mode:string,limit:number,speed:string|null,game_ids:number[]},coverage?:Report['coverage'],opening_advice?:{opening:string,color:string,errors:number,games:number,example:{game_id:number,ply:number},masters:{id:number,white:string,black:string,ply:number}[]}[],allocated:number,unallocated:number,roadmap:{theme:string,phase:string,speed:string,opportunities:number}[],items:{item_id:number,minutes:number,reason:string,themes:string[],reasons?:string[],phase?:string,source?:string,difficulty?:number|null}[]},items:{item_id:number,status:string|null,active:number,correct:number|null,hints:number|null,source?:string,kind?:string}[]}
type RatingGoal={id:number,name:string,category:string,system:string,target:number}
const percentFormat = new Intl.NumberFormat('pt-BR',{style:'percent',maximumFractionDigits:1})
const changeFormat = new Intl.NumberFormat('pt-BR',{signDisplay:'exceptZero',maximumFractionDigits:1})
const percent = (value?: number | null) => value == null ? '—' : percentFormat.format(value)
const centipawns = (value?: number | null) => value == null ? '—' : value.toLocaleString('pt-BR') + ' cp'
const context = (x: { phase: string, speed: string }) => [phaseLabel(x.phase),speedLabel(x.speed)].join(' · ')
const titleOf = (x: {theme:string,phase:string,speed:string},label:ThemeLabel) => label(x.theme) + ' · ' + context(x)

function DiagnosisOverview({report,label}: {report: Report,label:ThemeLabel}) {
  const priority = report.weaknesses[0]
  const example = priority?.examples[0]
  return <section className="coach-overview panel" aria-label="Resumo do diagnóstico">
    <div>
      <h2>Diagnóstico do seu jogo</h2>
      {priority ? <>
        <small>Prioridade de treino · {context(priority)}</small>
        <h3>{label(priority.theme)}</h3>
        <ResultsBar correct={priority.opportunities-priority.failures} incorrect={priority.failures}/>
        {example && <a href={'?game=' + example.game_id + '&ply=' + example.ply}>Rever uma posição da partida</a>}
      </> : <p>{report.coverage.analysed_games
        ? 'O recorte ainda não indica uma prioridade confirmada.'
        : 'Analise suas partidas para identificar os temas que merecem mais treino.'}</p>}
    </div>
    <dl className="coach-coverage">
      <div><dt>Partidas analisadas</dt><dd>{report.coverage.analysed_games} <small>de {report.coverage.personal_games}</small></dd></div>
      <div><dt>Lances próprios analisados</dt><dd>{report.coverage.analysed_plies} <small>de {report.coverage.own_plies}</small></dd></div>
      <div><dt>Oportunidades com evidência</dt><dd>{report.coverage.witnessed_plies}</dd></div>
    </dl>
  </section>
}

function DiagnosisDetails({report,latest,label,speed}: {report:Report,latest:boolean,label:ThemeLabel,speed:string}) {
  const [selected,setSelected] = useState<Competence>()
  const [role,setRole] = useState<ErrorGroup['role']>('own')
  const {competencies=[],strengths=[],weaknesses=[],phases=[],changes=[]} = (role==='own'?report:report.opponents)??{}
  const {transfer}=report
  const groupLabel = (row:Competence|Report['changes'][number]|Report['transfer'][number]) => titleOf(row,label)
  return <>
    <div className="toolbar" role="group" aria-label="Perspectiva das estatísticas">
      <span>Jogador avaliado</span>
      <button aria-pressed={role==='own'} onClick={()=>{setRole('own');setSelected(undefined)}}>Você</button>
      <button aria-pressed={role==='opponent'} onClick={()=>{setRole('opponent');setSelected(undefined)}}>Adversários</button>
    </div>
    <PerformanceTimeline endpoint="/coach/timeline" filter={new URLSearchParams(speed?{speed}:{}).toString()} perspective={role} label={label}/>
    <section className="panel coach-competencies">
      <h2>Competências por tema nas partidas</h2>
      <p>A perda média compara o melhor lance e o lance jogado, em centipawns (cp). Avaliações de mate ficam fora da média em cp.</p>
      {competencies.length ? <div className="table-scroll"><table>
        <thead><tr>
          <th>Tema · fase · ritmo</th><th>Acertos em oportunidades</th>
          <th>Intervalo de confiança da taxa de acertos (95%)</th><th>Perda média nas falhas</th><th>Posições</th>
        </tr></thead>
        <tbody>{competencies.map(x => <tr key={groupLabel(x)}>
          <th scope="row">{groupLabel(x)}</th>
          <td><ResultsBar correct={x.successes??x.opportunities-x.failures} incorrect={x.failures}/></td>
          <td>{[1-x.interval[1],1-x.interval[0]].map(percent).join(' a ')}{x.confidence === 'limited' && <small>Amostra pequena</small>}</td>
          <td>{centipawns(x.mean_loss_cp)}{x.cp_loss_samples !== undefined && x.cp_loss_samples < x.failures && <small>{x.cp_loss_samples} de {x.failures} falhas com avaliação em cp</small>}</td>
          <td>{!!x.positions?.length && <button onClick={() => setSelected(x)}>Ver nas suas partidas</button>}</td>
        </tr>)}</tbody>
      </table></div> : <p>Sem oportunidades observadas para este jogador no recorte.</p>}
    </section>
    <div className="stat-grid">
      <section className="panel"><h2>Forças observadas</h2>{strengths.map(x => <p key={groupLabel(x)}>{groupLabel(x)}</p>)}{!strengths.length && <p>Amostra insuficiente.</p>}</section>
      <section className="panel"><h2>Prioridades confirmadas</h2>{weaknesses.map(x => <p key={groupLabel(x)}>{groupLabel(x)}</p>)}{!weaknesses.length && <p>Amostra insuficiente.</p>}</section>
      <section className="panel">
        <h2>Perda média por fase e ritmo</h2>
        {phases.map(x => <p key={context(x)}><strong>{context(x)}</strong><br/>{centipawns(x.mean_loss_cp)} · {x.cp_loss_samples === undefined ? x.analysed + ' lances analisados' : x.cp_loss_samples + ' de ' + x.analysed + ' lances com avaliação em cp'}</p>)}
        {!phases.length && <p>Sem lances analisados no recorte.</p>}
      </section>
      <section className="panel">
        <h2>{latest ? 'Comparação com as partidas anteriores' : 'Comparação com o período anterior'}</h2>
        {changes.map(x => <div key={groupLabel(x)} className="coach-comparison">
          <h3>{groupLabel(x)}</h3>
          <p>Taxa de acertos anterior · {percent(x.previous_rate===undefined?undefined:1-x.previous_rate)} ({x.previous_n} oportunidades)</p>
          <p>Taxa de acertos atual · {percent(x.current_rate===undefined?undefined:1-x.current_rate)} ({x.current_n} oportunidades)</p>
          <p>Variação · {changeFormat.format(-100*x.failure_rate_change)} p.p.</p>
        </div>)}
        {!changes.length && <p>Amostras comparáveis insuficientes.</p>}
      </section>
      {role==='own'&&<section className="panel">
        <h2>Aplicação em partidas após o treino</h2>
        {transfer.map(x => <div key={groupLabel(x)} className="coach-comparison">
          <h3>{groupLabel(x)}</h3>
          <p>Taxa de acertos antes do treino · {percent(1-x.before_rate)} ({x.before_n} oportunidades)</p>
          <p>Taxa de acertos depois do treino · {percent(1-x.after_rate)} ({x.after_n} oportunidades)</p>
          {x.before_games!==undefined&&<p>Partidas distintas: {x.before_games} antes · {x.after_games} depois.</p>}
          {x.before_interval&&x.after_interval&&<p>Intervalo de 95% da taxa de erros: {x.before_interval.map(percent).join(' a ')} antes · {x.after_interval.map(percent).join(' a ')} depois.</p>}
          {x.evidence&&<p>{({insufficient:'Dados insuficientes para avaliar a evolução.',improving:'Indício de redução dos erros; a comparação não demonstra causalidade.',worsening:'Indício de aumento dos erros; reavaliar o tema.',inconclusive:'Variação inconclusiva; continue acompanhando.'})[x.evidence]}</p>}
          {x.confidence === 'limited' && <small>Amostra pequena</small>}
        </div>)}
        {!transfer.length && <p>Dados insuficientes para comparar antes e depois do treino.</p>}
      </section>}
    </div>
    <GameErrorGroups key={role} groups={report.error_groups ?? []} role={role} label={label}/>
    {!!selected?.positions?.length && <CoachPositions title={groupLabel(selected)} positions={selected.positions}
      failures={selected.failures} onClose={() => setSelected(undefined)}/>}
  </>
}

function GameErrorGroups({groups,role,label}: {groups:ErrorGroup[],role:ErrorGroup['role'],label:ThemeLabel}) {
  const [selected,setSelected]=useState<ErrorGroup>()
  const rows=groups.filter(group=>group.role===role)
  const roleLabel=role==='own'?'Meus erros':'Erros dos adversários'
  const statusCount=(count:number,singular:string,plural:string)=>count+' '+(count===1?singular:plural)
  return <section className="panel coach-competencies">
    <h2>Erros e punições nas partidas · {roleLabel}</h2>
    <p>{role==='own'?'Veja quantos dos seus erros o adversário puniu.':'Veja quantos erros dos adversários você aproveitou.'} A análise parte do erro que abriu a oportunidade e verifica a resposta imediata jogada.</p>
    {rows.length ? <div className="table-scroll"><table aria-label={roleLabel}>
      <thead><tr><th>Tema · fase · ritmo</th><th>Erros</th><th>Punidos</th><th>Não punidos</th><th>Sem confirmação</th><th>Taxa de punição nas respostas verificadas</th><th>Posições</th></tr></thead>
      <tbody>{rows.map(x => <tr key={titleOf(x,label)}>
        <th scope="row">{titleOf(x,label)}</th><td>{x.positions.length}</td>
        <td>{x.punished}</td><td>{x.unpunished}</td><td>{x.unknown}</td>
        <td>{percent(x.punished+x.unpunished ? x.punished/(x.punished+x.unpunished) : null)}</td>
        <td><button onClick={()=>setSelected(x)}>Ver nas suas partidas</button></td>
      </tr>)}</tbody>
    </table></div> : <p>Nenhum erro com tema identificado neste recorte.</p>}
    {selected && <CoachPositions title={roleLabel+' · '+titleOf(selected,label)} positions={selected.positions}
      summary={[statusCount(selected.punished,'punido','punidos'),statusCount(selected.unpunished,'não punido','não punidos'),selected.unknown+' sem confirmação'].join(' · ')}
      onClose={()=>setSelected(undefined)}/>}
  </section>
}

const planGoals: Record<string,string> = {general:'Geral',tactics:'Tática',defense:'Defesa',conversion:'Conversão',calculation:'Cálculo'}
const recentSessionKey = 'cb.coach.recent-session'
const speeds = ['rapid','blitz','bullet','classical']
const limits = [20,50,100,500]
const planGoalLabel = (goal?: string) => goal && Object.hasOwn(planGoals,goal) ? planGoals[goal] : undefined

function sessionToRestore() {
  const explicit = new URLSearchParams(location.search).get('coach')
  if(explicit !== null)return explicit
  try{return localStorage.getItem(recentSessionKey)}catch{return null}
}

const statusLabels: Record<string,string> = {
  active: 'Em andamento', passed: 'Resolvido', failed: 'Objetivo não alcançado', abandoned: 'Encerrado',
}

function SessionQueue({session,label}: {session: Session,label:ThemeLabel}) {
  const states = new Map(session.items.map(item => [item.item_id, item]))
  const next = session.items.find(item => item.active && (!item.status || item.status === 'active'))?.item_id
  return <section className="coach-queue" aria-label="Lista de treinamento">
    <div className="coach-queue-heading">
      <div><h3>Lista de treinamento</h3><small>{session.plan.allocated} min planejados · {session.plan.unallocated} min livres</small></div>
      <span>{session.completed_items}/{session.items.length} concluídos{session.retired_items > 0 && ' · ' + session.retired_items + ' retirados'}</span>
    </div>
    {session.items.length > 0 && <progress aria-label="Exercícios concluídos" max={session.items.length} value={session.completed_items}/>}
    <ol>{session.plan.items.map(item => {
      const state = states.get(item.item_id)
      const status = state?.status
      const nextUp = item.item_id === next
      const concealed = session.plan.practice_mode === 'mixed' && (!status || status === 'active')
      const statusLabel = status ? statusLabels[status] || status : !state?.active ? 'Indisponível' : nextUp ? 'A seguir' : 'Pendente'
      return <li key={item.item_id} aria-current={nextUp ? 'step' : undefined}>
        <div>
          <small>{item.reason === 'review_due' ? 'Revisão' : 'Novo exercício'} · {item.minutes} min</small>
          <strong>{concealed ? 'Identifique o tema da posição' : item.themes.map(label).join(' · ') || 'Exercício de xadrez'}</strong>
          {!concealed && state?.source==='personal' && (
            <small>{personalTactics[state.kind==='refutation'?'refutation':'correction'].label}</small>
          )}
          <small>{[item.phase && phaseLabel(item.phase),item.source && sourceLabel(item.source)].filter(Boolean).join(' · ')}</small>
          {!concealed && !!item.reasons?.length && <p>{item.reasons.join(' · ')}</p>}
        </div>
        <span className="coach-item-state">{statusLabel}</span>
      </li>
    })}</ol>
  </section>
}

export default function Coach(){
const {catalog}=useThemeCatalog()
const labels=themeLabels(catalog)
const label=(value:string)=>labels[value]??value.replaceAll('_',' ')
const [speed,setSpeed]=useState('rapid'),[days,setDays]=useState(30),[mode,setMode]=useState('latest'),[limit,setLimit]=useState(20),[minutes,setMinutes]=useState(20),[goal,setGoal]=useState('general'),[r,setR]=useState<Report>(),[s,setS]=useState<Session>(),[solving,setSolving]=useState(false),[error,setError]=useState(''),[working,setWorking]=useState(false),[adherence,setAdherence]=useState<{sessions:number,completed:number,planned_items:number,attempted_items:number,retired_items:number}>();
const [goals,setGoals]=useState<RatingGoal[]>([]),[selectedGoal,setSelectedGoal]=useState(''),[planStale,setPlanStale]=useState(false);
const [restoreId]=useState(sessionToRestore)
const [restoring,setRestoring]=useState(restoreId!==null)
const busy=working||restoring
const mounted=useRef(false)
const startButton=useRef<HTMLButtonElement>(null),planStatus=useRef<HTMLParagraphElement>(null)
const focusPlan=useRef(false)
const pendingItems=s?.items.filter(x=>x.active&&(!x.status||x.status==='active'))??[]
const started=s?.items.some(x=>x.status)
useEffect(()=>{
  if(busy||!focusPlan.current)return
  focusPlan.current=false
  if(startButton.current&&!startButton.current.disabled)startButton.current.focus()
  else planStatus.current?.focus()
},[busy])

useEffect(()=>{let live=true;api<RatingGoal[]>('/goals').then(x=>{if(live)setGoals(x)}).catch(e=>{if(live)setError(String(e))});return()=>{live=false}},[]);
const post=<T,>(path:string,body?:object)=>api<T>('/coach'+path,{method:'POST',body:body?JSON.stringify(body):undefined})
async function loadAdherence(){setAdherence(await api('/coach/adherence'))}
useEffect(()=>{let live=true;setR(undefined);api<Report>('/coach/report?'+new URLSearchParams({days:String(days),limit:String(limit),mode,include_positions:'true',include_practice:'false',...(speed?{speed}:{})})).then(x=>{if(live)setR(x)}).catch(e=>{if(live)setError(String(e))});return()=>{live=false}},[speed,days,limit,mode]);
function showSession(session: Session) {
  const {plan}=session
  setS(session)
  setGoal(plan.goal && planGoalLabel(plan.goal) ? plan.goal : 'general')
  setMinutes(plan.minutes ?? (plan.allocated+plan.unallocated))
  if(plan.scope){
    const {mode,speed,limit}=plan.scope
    if(mode==='latest'||mode==='period')setMode(mode)
    if(speed===null||speeds.includes(speed))setSpeed(speed??'')
    if(limits.includes(limit))setLimit(limit)
  }
  setSelectedGoal('')
  setPlanStale(false)
}

function rememberSession(session: Session) {
  if(!mounted.current)return
  try{localStorage.setItem(recentSessionKey,String(session.id))}catch{}
  const url=new URL(location.href)
  url.searchParams.delete('page')
  url.searchParams.set('coach',String(session.id))
  history.replaceState(history.state,'',url)
}

useEffect(()=>{
  mounted.current=true
  const controller=new AbortController()
  void loadAdherence().catch(e=>{if(!controller.signal.aborted)setError(String(e))})
  async function restore(){
    if(restoreId===null)return
    try{
      const id=Number(restoreId)
      if(!/^\d+$/.test(restoreId)||!Number.isSafeInteger(id)||id<=0)throw new Error('Identificador de sessão inválido.')
      const session=await api<Session>('/coach/sessions/'+id,{signal:controller.signal})
      if(!controller.signal.aborted)showSession(session)
    }catch(e){
      if(!controller.signal.aborted)setError(String(e))
    }finally{
      if(!controller.signal.aborted)setRestoring(false)
    }
  }
  void restore()
  return()=>{mounted.current=false;controller.abort()}
},[restoreId]);

async function action(fn:()=>Promise<void>){if(busy)return;setWorking(true);setError('');try{await fn();await loadAdherence()}catch(e){setError(String(e))}finally{setWorking(false)}}
async function leavePractice(session: Session) {
  setSolving(false)
  await action(async()=>setS(await api<Session>('/coach/sessions/'+session.id)))
}
if(solving&&s)return <PuzzleSession ids={pendingItems.map(x=>x.item_id)} mode="session" contextId={s.id} hideContext={s.plan.practice_mode==='mixed'} onExit={()=>void leavePractice(s)} onDone={()=>void leavePractice(s)}/>;
return <section className="coach-home"><h1>Treinador diário</h1><p>Competências observadas e prática orientada por evidências.</p>
{started&&!s?.completed_at&&!planStale&&pendingItems.length>0&&<div className="toolbar">
  <button type="button" disabled={busy} onClick={()=>startButton.current?.focus()}>Ir para o treino em andamento</button>
</div>}
<CoachCurriculum label={label} sessionBusy={busy} onSession={async id=>{
  const session=await api<Session>('/coach/sessions/'+id)
  if(!mounted.current)return
  showSession(session)
  rememberSession(session)
  await loadAdherence()
}}/><div className="coach-setup panel"><h2>Preparar sessão</h2><label>Meta de rating (opcional)<select disabled={busy} value={selectedGoal} onChange={e=>{const value=e.target.value;setSelectedGoal(value);setPlanStale(true);const selected=goals.find(g=>String(g.id)===value);if(selected?.category==='puzzles')setGoal('tactics');else if(selected)setSpeed(selected.category)}}><option value="">Sem meta selecionada</option>{goals.map(g=><option key={g.id} value={g.id}>{g.name} · {g.target} {g.system} · {g.category}</option>)}</select></label>{selectedGoal&&<p>Para metas de jogo, o ritmo é selecionado automaticamente. A meta de puzzles seleciona o foco tático; o rating não determina a dificuldade.</p>}<div className="toolbar"><label>Ritmo<select disabled={busy} value={speed} onChange={e=>{setSpeed(e.target.value);setPlanStale(true)}}><option value="">Todos</option>{speeds.map(v=><option key={v}>{v}</option>)}</select></label><label>Recorte<select disabled={busy} value={mode} onChange={e=>{setMode(e.target.value);setPlanStale(true)}}><option value="period">Período</option><option value="latest">Últimas N partidas</option></select></label><label>Período<select disabled={busy||mode==='latest'} value={days} onChange={e=>{setDays(+e.target.value);setPlanStale(true)}}>{[7,30,90,365].map(v=><option key={v} value={v}>{v} dias</option>)}</select></label><label>Últimas partidas<select disabled={busy} value={limit} onChange={e=>{setLimit(+e.target.value);setPlanStale(true)}}>{limits.map(v=><option key={v}>{v}</option>)}</select></label></div></div>{error&&<p role="alert" className="error">{error}</p>}
<div className="panel coach-plan" id="coach-session"><h2>Plano de hoje</h2><div className="toolbar"><label>Minutos<input type="number" min={5} max={180} disabled={busy} value={minutes} onChange={e=>{setMinutes(+e.target.value);setPlanStale(true)}}/></label><label>Objetivo<select disabled={busy} value={goal} onChange={e=>{setGoal(e.target.value);setPlanStale(true)}}>{Object.entries(planGoals).map(([v,label])=><option key={v} value={v}>{label}</option>)}</select></label><button className="primary-action" disabled={busy} onClick={()=>void action(async()=>{
  const session=await post<Session>('/sessions',{minutes,speed:speed||null,goal,mode,limit,days})
  if(!mounted.current)return
  setS(session)
  setPlanStale(false)
  rememberSession(session)
  focusPlan.current=true
})}>Montar plano</button>
{s&&<button ref={startButton} disabled={busy||planStale||!!s.completed_at||!pendingItems.length}
  onClick={()=>{rememberSession(s);setSolving(true)}}>{started?'Retomar treino':'Iniciar treino'}</button>}
</div>
{restoring&&<p role="status">Carregando sessão…</p>}
{s&&<p>Sessão #{s.id}{s.day&&' · '+s.day.split('-').reverse().join('/')} · {planGoalLabel(s.plan.goal)??'Objetivo não registrado'}</p>}
{s&&<p ref={planStatus} tabIndex={-1} role="status">{planStale
  ? 'As opções mudaram. Monte o plano novamente para aplicá-las.'
  : s.completed_at ? 'Sessão concluída.'
  : pendingItems.length ? 'Plano pronto · '+pendingItems.length+' '+(pendingItems.length===1?'exercício disponível.':'exercícios disponíveis.')
  : s.items.length ? 'Nenhum exercício pendente.'
  : (s.plan.scope?.mode??mode)==='latest' ? 'Nenhuma posição disponível neste recorte. Analise partidas recentes ou escolha Período para incluir puzzles importados.'
  : 'Gere exercícios pessoais ou importe puzzles para montar o plano.'}</p>}
{adherence&&<p>Adesão: {adherence.completed}/{adherence.sessions} sessões concluídas · {adherence.attempted_items}/{adherence.planned_items} exercícios realizados · {adherence.retired_items} retirados.</p>}{s&&<>{s.plan.scope&&<p>Base do treino: {s.plan.scope.game_ids.length} partidas selecionadas · {s.plan.coverage?.analysed_games??0} com análise disponível. {s.plan.coverage&&s.plan.coverage.analysed_games<s.plan.scope.game_ids.length?'Analise as partidas restantes para completar o diagnóstico.':''}</p>}{s.plan.opening_advice?.map(x=><div className="panel" key={x.opening+x.color}><h3>Estudar {x.opening} · {x.color==='white'?'Brancas':'Pretas'}</h3><p>{x.errors} erros críticos em {x.games} partidas do recorte</p><button onClick={()=>location.assign('?game='+x.example.game_id+'&ply='+x.example.ply+'&return_to='+encodeURIComponent('?coach='+s.id))}>Rever seu erro</button>{x.masters.map(m=><button key={m.id+':'+m.ply} onClick={()=>location.assign('?game='+m.id+'&ply='+m.ply+'&return_to='+encodeURIComponent('?coach='+s.id))}>{m.white} × {m.black} · posição de referência</button>)}</div>)}<SessionQueue session={s} label={label}/>{s.plan.roadmap.length > 0 && <div className="coach-roadmap"><h3>Temas para acompanhar</h3><ul>{s.plan.roadmap.map(x => <li key={x.theme+x.phase+x.speed}><strong>{label(x.theme)}</strong> · {context(x)} · {x.opportunities} oportunidades</li>)}</ul></div>}<button disabled={busy||planStale||!s.completed_items||s.completed_items+s.retired_items!==s.items.length||!!s.completed_at} onClick={()=>void action(async()=>setS(await post<Session>('/sessions/'+s.id+'/complete')))}>{s.completed_at?'Concluído':'Concluir sessão'}</button></>}</div>
{r && <DiagnosisOverview report={r} label={label}/>}<details className="coach-diagnostics"><summary>Ver diagnóstico e evolução</summary>{r ? <DiagnosisDetails report={r} latest={mode==='latest'} label={label} speed={speed}/> : <p>Carregando diagnóstico…</p>}</details>
</section>}
