import {useEffect,useState} from 'react'
import {api} from './api'
import PuzzleSession from './PuzzleSession'
import './coach.css'
type Competence={theme:string,phase:string,speed:string,opportunities:number,failures:number,failure_rate:number,interval:number[],confidence:string,mean_loss_pp:number,expected_score_loss:number|null,priority:number,examples:{game_id:number,ply:number}[]}
type Practice={attempts:number,unassisted_correct:number,rate:number|null}
type Report={coverage:{personal_games:number,analysed_games:number,own_plies:number,analysed_plies:number,witnessed_plies:number},competencies:Competence[],strengths:Competence[],weaknesses:Competence[],phases:{phase:string,speed:string,analysed:number,mean_loss_pp:number,critical:number}[],changes:{theme:string,phase:string,speed:string,current_n:number,previous_n:number,failure_rate_change:number}[],practice:{novel:Practice,repeat:Practice,retention_3d:Practice,unseen_external:Practice,elapsed_minutes:number},adaptive_practice?:{theme:string,phase:string,source:string,novel:number,unassisted:number,rate:number|null,repeat:number,repeat_correct:number,sufficient:boolean,target_difficulty:number|null}[],transfer:{theme:string,phase:string,speed:string,before_n:number,after_n:number,before_rate:number,after_rate:number,confidence:string}[]}
type Session={id:number,completed_at:string|null,completed_items:number,retired_items:number,plan:{scope?:{mode:string,limit:number,speed:string|null,game_ids:number[]},coverage?:Report['coverage'],opening_advice?:{opening:string,color:string,errors:number,games:number,example:{game_id:number,ply:number},masters:{id:number,white:string,black:string,ply:number}[]}[],allocated:number,unallocated:number,roadmap:{theme:string,phase:string,speed:string,opportunities:number}[],items:{item_id:number,minutes:number,reason:string,themes:string[],reasons?:string[],phase?:string,source?:string,difficulty?:number|null}[]},items:{item_id:number,status:string|null,active:number,correct:number|null,hints:number|null}[]}
type RatingGoal={id:number,name:string,category:string,system:string,target:number}
const percent=(v:number|null)=>v===null?'—':(100*v).toFixed(1)+'%'
const labels: Record<string, string> = {
  opening: 'Abertura', middlegame: 'Meio-jogo', endgame: 'Final',
  rapid: 'Rápido', blitz: 'Blitz', bullet: 'Bullet', classical: 'Clássico', unknown: 'Desconhecido',
  fork: 'Garfo', pin: 'Cravada', skewer: 'Espeto', discovered_attack: 'Ataque descoberto',
  deflection: 'Desvio', attraction: 'Atração', interference: 'Interferência', overload: 'Sobrecarga',
  remove_defender: 'Remoção do defensor', zwischenzug: 'Lance intermediário', sacrifice: 'Sacrifício',
  material: 'Ganho de material', mate: 'Mate', defense: 'Defesa', unclassified: 'Tema geral',
  lichess: 'Lichess', book: 'Livro', personal: 'Minhas partidas', historical: 'Acervo histórico',
}
const label = (value: string) => labels[value] ?? value.replaceAll('_', ' ')
const context = (x: { phase: string, speed: string }) => [label(x.phase), label(x.speed)].join(' · ')

function DiagnosisOverview({report}: {report: Report}) {
  const priority = report.weaknesses[0]
  const example = priority?.examples[0]
  return <section className="coach-overview panel" aria-label="Resumo do diagnóstico">
    <div>
      <h2>Diagnóstico do seu jogo</h2>
      {priority ? <>
        <small>Prioridade de treino · {context(priority)}</small>
        <h3>{label(priority.theme)}</h3>
        <p>{priority.failures} falhas em {priority.opportunities} oportunidades observadas.</p>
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

const statusLabels: Record<string,string> = {
  active: 'Em andamento', passed: 'Resolvido', failed: 'Objetivo não alcançado', abandoned: 'Encerrado',
}

function SessionQueue({session}: {session: Session}) {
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
      const statusLabel = status ? statusLabels[status] || status : !state?.active ? 'Indisponível' : nextUp ? 'A seguir' : 'Pendente'
      return <li key={item.item_id} aria-current={nextUp ? 'step' : undefined}>
        <div>
          <small>{item.reason === 'review_due' ? 'Revisão' : 'Novo exercício'} · {item.minutes} min</small>
          <strong>{item.themes.map(label).join(' · ') || 'Exercício de xadrez'}</strong>
          <small>{[item.phase, item.source].filter((x): x is string => !!x).map(label).join(' · ')}</small>
          {!!item.reasons?.length && <p>{item.reasons.join(' · ')}</p>}
        </div>
        <span className="coach-item-state">{statusLabel}</span>
      </li>
    })}</ol>
  </section>
}

export default function Coach(){const [speed,setSpeed]=useState('rapid'),[days,setDays]=useState(30),[mode,setMode]=useState('latest'),[limit,setLimit]=useState(20),[minutes,setMinutes]=useState(20),[goal,setGoal]=useState('general'),[r,setR]=useState<Report>(),[s,setS]=useState<Session>(),[solving,setSolving]=useState(false),[error,setError]=useState(''),[busy,setBusy]=useState(false),[adherence,setAdherence]=useState<{sessions:number,completed:number,planned_items:number,attempted_items:number,retired_items:number}>();
const [goals,setGoals]=useState<RatingGoal[]>([]),[selectedGoal,setSelectedGoal]=useState(''),[planStale,setPlanStale]=useState(false);
useEffect(()=>{let live=true;api<RatingGoal[]>('/goals').then(x=>{if(live)setGoals(x)}).catch(e=>{if(live)setError(String(e))});return()=>{live=false}},[]);
const post=<T,>(path:string,body?:object)=>api<T>('/coach'+path,{method:'POST',body:body?JSON.stringify(body):undefined})
async function loadAdherence(){setAdherence(await api('/coach/adherence'))}
useEffect(()=>{let live=true;setR(undefined);api<Report>('/coach/report?'+new URLSearchParams({days:String(days),limit:String(limit),mode,...(speed?{speed}:{})})).then(x=>{if(live)setR(x)}).catch(e=>{if(live)setError(String(e))});return()=>{live=false}},[speed,days,limit,mode]);
useEffect(()=>{void loadAdherence().catch(e=>setError(String(e)));const sid=Number(new URLSearchParams(location.search).get('coach'));if(sid)api<Session>('/coach/sessions/'+sid).then(setS).catch(e=>setError(String(e)))},[]);
async function action(fn:()=>Promise<void>){if(busy)return;setBusy(true);setError('');try{await fn();await loadAdherence()}catch(e){setError(String(e))}finally{setBusy(false)}}
if(solving&&s)return <PuzzleSession ids={s.items.filter(x=>x.active&&(!x.status||x.status==='active')).map(x=>x.item_id)} mode="session" contextId={s.id} onExit={()=>{setSolving(false);void api<Session>('/coach/sessions/'+s.id).then(setS)}} onDone={()=>{setSolving(false);void api<Session>('/coach/sessions/'+s.id).then(setS)}}/>;
return <section className="coach-home"><h1>Treinador diário</h1><p>Competências observadas e prática orientada por evidências.</p><div className="coach-setup panel"><h2>Preparar sessão</h2><label>Meta de rating (opcional)<select value={selectedGoal} onChange={e=>{const value=e.target.value;setSelectedGoal(value);setPlanStale(true);const selected=goals.find(g=>String(g.id)===value);if(selected?.category==='puzzles')setGoal('tactics');else if(selected)setSpeed(selected.category)}}><option value="">Sem meta selecionada</option>{goals.map(g=><option key={g.id} value={g.id}>{g.name} · {g.target} {g.system} · {g.category}</option>)}</select></label>{selectedGoal&&<p>Para metas de jogo, o ritmo é selecionado automaticamente. A meta de puzzles seleciona o foco tático; o rating não determina a dificuldade.</p>}<div className="toolbar"><label>Ritmo<select value={speed} onChange={e=>{setSpeed(e.target.value);setPlanStale(true)}}><option value="">Todos</option>{['rapid','blitz','bullet','classical'].map(v=><option key={v}>{v}</option>)}</select></label><label>Recorte<select value={mode} onChange={e=>{setMode(e.target.value);setPlanStale(true)}}><option value="period">Período</option><option value="latest">Últimas N partidas</option></select></label><label>Período<select disabled={mode==='latest'} value={days} onChange={e=>{setDays(+e.target.value);setPlanStale(true)}}>{[7,30,90,365].map(v=><option key={v} value={v}>{v} dias</option>)}</select></label><label>Últimas partidas<select value={limit} onChange={e=>{setLimit(+e.target.value);setPlanStale(true)}}>{[20,50,100,500].map(v=><option key={v}>{v}</option>)}</select></label></div></div>{error&&<p role="alert" className="error">{error}</p>}{r && <DiagnosisOverview report={r}/>}<details className="coach-diagnostics"><summary>Ver diagnóstico e evolução</summary>{r?<><div className="panel table-scroll"><h2>Competências por tema</h2><table><thead><tr><th>Tema / fase / ritmo</th><th>Falhas</th><th>Taxa e intervalo 95%</th><th>Perda média</th><th>Evidência</th></tr></thead><tbody>{r.competencies.map(x=><tr key={x.theme+x.phase+x.speed}><td>{label(x.theme)} · {context(x)}</td><td>{x.failures}/{x.opportunities}</td><td>{percent(x.failure_rate)} ({x.interval.map(percent).join('–')})</td><td>{x.mean_loss_pp} p.p.</td><td>{x.confidence==='limited'?'Amostra limitada':'Observada'} {x.examples.map(e=><a key={e.game_id+':'+e.ply} href={'?game='+e.game_id+'&ply='+e.ply}> #{e.game_id}:{e.ply}</a>)}</td></tr>)}</tbody></table>{!r.competencies.length&&<p>Sem oportunidades táticas demonstradas.</p>}</div><div className="stat-grid"><div className="panel"><h2>Forças observadas</h2>{r.strengths.map(x=><p key={x.theme+x.phase+x.speed}>{label(x.theme)} · {context(x)}</p>)}{!r.strengths.length&&<p>Amostra insuficiente.</p>}</div><div className="panel"><h2>Prioridades confirmadas</h2>{r.weaknesses.map(x=><p key={x.theme+x.phase+x.speed}>{label(x.theme)} · {context(x)}</p>)}{!r.weaknesses.length&&<p>Amostra insuficiente.</p>}</div><div className="panel"><h2>Fases</h2>{r.phases.map(x=><p key={x.phase+x.speed}>{context(x)}: {x.mean_loss_pp} p.p. ({x.analysed} lances)</p>)}</div><div className="panel"><h2>Mudanças em relação ao período anterior</h2>{r.changes.map(x=><p key={x.theme+x.phase+x.speed}>{label(x.theme)} · {context(x)}: {(x.failure_rate_change*100).toFixed(1)} p.p. ({x.previous_n} → {x.current_n})</p>)}{!r.changes.length&&<p>Amostras comparáveis insuficientes.</p>}</div><div className="panel"><h2>Prática sem dicas</h2><p>Primeira tentativa por posição: {percent(r.practice.novel.rate)} ({r.practice.novel.attempts})</p><p>Puzzles externos inéditos no treino: {percent(r.practice.unseen_external.rate)} ({r.practice.unseen_external.attempts})</p><p>Repetição: {percent(r.practice.repeat.rate)} ({r.practice.repeat.attempts})</p><p>Retenção após ≥3 dias: {percent(r.practice.retention_3d.rate)} ({r.practice.retention_3d.attempts})</p><p>Tempo decorrido nas tentativas: {r.practice.elapsed_minutes} min</p></div><div className="panel"><h2>Aplicação em partidas após o treino</h2>{r.transfer.map(x=><p key={x.theme+x.phase+x.speed}>{label(x.theme)} · {context(x)}: {percent(x.before_rate)} → {percent(x.after_rate)} ({x.before_n}/{x.after_n} oportunidades; {x.confidence==='limited'?'amostra limitada':'observação'})</p>)}{!r.transfer.length&&<p>Dados insuficientes para comparar antes e depois do treino.</p>}</div></div></>:<p>Carregando diagnóstico…</p>}{r?.adaptive_practice&&<div className="panel table-scroll"><h2>Adaptação por tema e fase</h2><p>Primeira tentativa sem dicas por posição; fontes separadas. Alvo de dificuldade refere-se ao rating dos puzzles, não ao seu Elo.</p><table><thead><tr><th>Tema / fase</th><th>Fonte</th><th>Inéditos sem dicas</th><th>Repetições sem dicas</th><th>Alvo de dificuldade</th></tr></thead><tbody>{r.adaptive_practice.map(x=><tr key={x.theme+x.phase+x.source}><td>{label(x.theme)} · {label(x.phase)}</td><td>{label(x.source)}</td><td>{x.unassisted}/{x.novel} · {percent(x.rate)}{!x.sufficient?" (amostra limitada)":""}</td><td>{x.repeat_correct}/{x.repeat}</td><td>{x.target_difficulty??"—"}</td></tr>)}</tbody></table></div>}</details><div className="panel coach-plan"><h2>Plano de hoje</h2><div className="toolbar"><label>Minutos<input type="number" min={5} max={180} value={minutes} onChange={e=>{setMinutes(+e.target.value);setPlanStale(true)}}/></label><label>Objetivo<select value={goal} onChange={e=>{setGoal(e.target.value);setPlanStale(true)}}>{Object.entries({general:'Geral',tactics:'Tática',defense:'Defesa',conversion:'Conversão',calculation:'Cálculo'}).map(([v,label])=><option key={v} value={v}>{label}</option>)}</select></label><button className="primary-action" disabled={busy} onClick={()=>void action(async()=>{setS(await post<Session>('/sessions',{minutes,speed:speed||null,goal,mode,limit,days}));setPlanStale(false)})}>Montar plano</button></div>{adherence&&<p>Adesão: {adherence.completed}/{adherence.sessions} sessões concluídas · {adherence.attempted_items}/{adherence.planned_items} exercícios realizados · {adherence.retired_items} retirados.</p>}{s&&<>{planStale&&<p role="status">As opções mudaram. Monte o plano novamente para aplicá-las.</p>}{s.plan.scope&&<p>Base do treino: {s.plan.scope.game_ids.length} partidas selecionadas · {s.plan.coverage?.analysed_games??0} com análise disponível. {s.plan.coverage&&s.plan.coverage.analysed_games<s.plan.scope.game_ids.length?'Analise as partidas restantes para completar o diagnóstico.':''}</p>}{s.plan.opening_advice?.map(x=><div className="panel" key={x.opening+x.color}><h3>Estudar {x.opening} · {x.color==='white'?'Brancas':'Pretas'}</h3><p>{x.errors} erros críticos em {x.games} partidas do recorte</p><button onClick={()=>location.assign('?game='+x.example.game_id+'&ply='+x.example.ply+'&return_to='+encodeURIComponent('?coach='+s.id))}>Rever seu erro</button>{x.masters.map(m=><button key={m.id+':'+m.ply} onClick={()=>location.assign('?game='+m.id+'&ply='+m.ply+'&return_to='+encodeURIComponent('?coach='+s.id))}>{m.white} × {m.black} · posição de referência</button>)}</div>)}<button disabled={busy||planStale||!s.items.some(x=>x.active&&(!x.status||x.status==='active'))} onClick={()=>setSolving(true)}>Iniciar treino</button><SessionQueue session={s}/>{!s.items.length&&<p>{mode==='latest'?'Nenhuma posição disponível neste recorte. Analise partidas recentes ou escolha Período para incluir puzzles importados.':'Gere exercícios pessoais ou importe puzzles para montar o plano.'}</p>}{s.plan.roadmap.length > 0 && <div className="coach-roadmap"><h3>Temas para acompanhar</h3><ul>{s.plan.roadmap.map(x => <li key={x.theme+x.phase+x.speed}><strong>{label(x.theme)}</strong> · {context(x)} · {x.opportunities} oportunidades</li>)}</ul></div>}<button disabled={busy||planStale||!s.completed_items||s.completed_items+s.retired_items!==s.items.length||!!s.completed_at} onClick={()=>void action(async()=>setS(await post<Session>('/sessions/'+s.id+'/complete')))}>{s.completed_at?'Concluído':'Concluir sessão'}</button></>}</div></section>}
