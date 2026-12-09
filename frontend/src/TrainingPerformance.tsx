import {useEffect,useState} from 'react'
import Board from './Board'
import PerformanceTimeline,{ResultsBar} from './PerformanceTimeline'
import {PositionsDialog} from './CoachPositions'
import {api} from './api'
import {phaseLabel,sourceLabel,speedLabel,themeLabels,useThemeCatalog} from './studyThemes'
import './coach.css'

type Attempt={attempt_id:number,item_id:number,correct:boolean,finished_at:string,hints:number,source:string}
type Group={theme:string,phase:string,speed:string,attempts:number,correct:number,incorrect:number,unique_items:number,positions?:Attempt[]}
type Practice={attempts:number,unassisted_correct:number,rate:number|null}
type Stats={attempts:number,correct:number,incorrect:number,unique_items:number,repeat:number,contexts?:Group[],
  practice?:{novel:Practice,repeat:Practice,retention_3d:Practice,unseen_external:Practice,elapsed_minutes:number},
  adaptive_practice?:{theme:string,phase:string,source:string,novel:number,unassisted:number,rate:number|null,repeat:number,repeat_correct:number,sufficient:boolean,target_difficulty:number|null}[]}
type AttemptReview={item:{fen:string,turn:'white'|'black'},answer_san:string[],solution_san?:string[][],
  mistakes?:{san:string}[],title?:string|null}
const sources=['personal','historical','historical_study','lichess','book','opening','endgame','endgame_recognition']
const percentage=new Intl.NumberFormat('pt-BR',{style:'percent',maximumFractionDigits:1})
const rate=(value:number|null)=>value==null?'—':percentage.format(value)
const completion=(value:string)=>new Date(value).toLocaleString('pt-BR',{dateStyle:'short',timeStyle:'short'})

function AttemptPosition({attempt}: {attempt:Attempt}) {
  const [data,setData]=useState<AttemptReview>(),[error,setError]=useState(false)
  useEffect(()=>{
    const controller=new AbortController()
    void api<AttemptReview>('/training/attempts/'+attempt.attempt_id,{signal:controller.signal}).then(setData)
      .catch(()=>{if(!controller.signal.aborted)setError(true)})
    return ()=>controller.abort()
  },[attempt.attempt_id])
  return <div className="coach-position-preview">
    <h3>{attempt.correct?'Acerto':'Falha'} · {data?.title??sourceLabel(attempt.source)}</h3>
    <p>{completion(attempt.finished_at)} · {attempt.hints} dicas</p>
    <div className="coach-position-board">{data?<Board fen={data.item.fen} flipped={data.item.turn==='black'} steady/>:
      error?<p role="alert">Não foi possível carregar a tentativa.</p>:<p role="status">Carregando posição…</p>}</div>
    {data&&<>
      <p>Lances jogados · {data.answer_san.join(' ')||'Nenhum lance registrado'}</p>
      {!!data.mistakes?.length&&<p>Lances rejeitados · {data.mistakes.map(x=>x.san).join(', ')}</p>}
      {!!data.solution_san?.[0]?.length&&<p>Linha de referência · {data.solution_san[0].join(' ')}</p>}
    </>}
  </div>
}

function ExercisePositions({title,group,onClose}: {title:string,group:Group,onClose:()=>void}) {
  const [index,setIndex]=useState(0)
  const positions=group.positions??[]
  const attempt=positions[index]
  return <PositionsDialog title={title} onClose={onClose}
    summary={group.attempts+' tentativas · '+group.correct+' acertos · '+group.incorrect+' falhas · '+group.unique_items+' exercícios'}>
    <div className="coach-positions-grid">
      <ul aria-label="Tentativas do recorte">{positions.map((x,i)=><li key={x.attempt_id}>
        <button aria-pressed={i===index} onClick={()=>setIndex(i)}>
          <span><strong>{sourceLabel(x.source)}</strong><small>{completion(x.finished_at)}</small></span>
          <span className="coach-position-result" data-failed={!x.correct}>{x.correct?'Acerto':'Falha'}</span>
        </button>
      </li>)}</ul>
      {attempt&&<AttemptPosition key={attempt.attempt_id} attempt={attempt}/>}
    </div>
  </PositionsDialog>
}

export default function TrainingPerformance(){
  const {catalog}=useThemeCatalog()
  const labels=themeLabels(catalog)
  const label=(key:string)=>labels[key]??key.replaceAll('_',' ')
  const title=(g:Group)=>[label(g.theme),phaseLabel(g.phase),speedLabel(g.speed)].join(' · ')
  const [source,setSource]=useState(''),[days,setDays]=useState(30),[data,setData]=useState<Stats>(),[error,setError]=useState('')
  const [selected,setSelected]=useState<Group>()
  useEffect(()=>{
    const controller=new AbortController()
    setData(undefined);setError('');setSelected(undefined)
    const query=new URLSearchParams({source,days:String(days),include_positions:'true'})
    void api<Stats>('/training/performance?'+query,{signal:controller.signal}).then(result=>{
      if(!controller.signal.aborted)setData(result)
    }).catch(e=>{if(!controller.signal.aborted)setError(String(e))})
    return ()=>controller.abort()
  },[source,days])

  return <section className="panel coach-competencies">
    <h2>Desempenho nos exercícios</h2>
    <div className="toolbar">
      <label>Origem<select aria-label="Origem dos exercícios" value={source} onChange={e=>setSource(e.target.value)}>
        <option value="">Todas as origens</option>{sources.map(key=><option key={key} value={key}>{sourceLabel(key)}</option>)}
      </select></label>
      <label>Período<select value={days} onChange={e=>setDays(+e.target.value)}>
        {[7,30,90,365,36500].map(d=><option key={d} value={d}>{d===36500?'Todo período':d+' dias'}</option>)}
      </select></label>
    </div>
    <PerformanceTimeline endpoint="/training/performance/timeline" filter={new URLSearchParams({source}).toString()} perspective="own" label={label}/>
    {error?<p role="alert">{error}</p>:!data?<p role="status">Carregando tentativas…</p>:<>
      <div className="stat-grid">{[['Tentativas',data.attempts],['Taxa de acertos',rate(data.attempts?data.correct/data.attempts:null)],
        ['Acertos',data.correct],['Falhas',data.incorrect],['Exercícios distintos',data.unique_items],['A repetir (total)',data.repeat]].map(([label,value])=>
        <div className="panel stat" key={label}><span>{label}</span><strong className={label==='Acertos'?'performance-correct':label==='Falhas'?'performance-incorrect':undefined}>{value}</strong></div>)}</div>
      {data.attempts?<>
        <p>As tentativas incluem repetições. O ritmo vem da partida de origem quando o exercício tem esse registro.</p>
        {!!data.contexts?.length&&<div className="table-scroll"><table>
          <thead><tr><th>Tema · fase · ritmo</th><th>Exercícios</th><th>Acertos em tentativas</th><th>Posições</th></tr></thead>
          <tbody>{data.contexts.map(row=><tr key={JSON.stringify([row.theme,row.phase,row.speed])}>
            <th scope="row">{title(row)}</th><td>{row.unique_items}</td><td><ResultsBar correct={row.correct} incorrect={row.incorrect}/></td>
            <td>{!!row.positions?.length&&<button onClick={()=>setSelected(row)}>Ver exercícios</button>}</td>
          </tr>)}</tbody>
        </table></div>}
      </>:<p>Nenhuma tentativa com resultado neste recorte.</p>}
      {data.practice&&<details>
        <summary>Histórico de prática sem dicas · todas as origens e períodos</summary>
        {([
          ['Primeira tentativa por posição',data.practice.novel],['Puzzles externos inéditos',data.practice.unseen_external],
          ['Repetição',data.practice.repeat],['Repetição após pelo menos 3 dias',data.practice.retention_3d],
        ] as const).map(([name,x])=><p key={name}>{name} · {x.unassisted_correct}/{x.attempts} acertos sem dicas ({rate(x.rate)})</p>)}
        <p>Tempo decorrido nas tentativas · {data.practice.elapsed_minutes} min</p>
        {!!data.adaptive_practice?.length&&<div className="table-scroll"><table>
          <thead><tr><th>Tema · fase</th><th>Origem</th><th>Acertos sem dicas / inéditos</th><th>Taxa de acertos sem dicas</th><th>Acertos em repetições</th><th>Dificuldade-alvo dos puzzles</th></tr></thead>
          <tbody>{data.adaptive_practice.map(row=><tr key={JSON.stringify([row.theme,row.phase,row.source])}>
            <th scope="row">{label(row.theme)} · {phaseLabel(row.phase)}</th><td>{sourceLabel(row.source)}</td>
            <td>{row.unassisted}/{row.novel}</td><td>{rate(row.rate)}{!row.sufficient&&' · amostra pequena'}</td>
            <td>{row.repeat_correct}/{row.repeat}</td><td>{row.target_difficulty??'—'}</td>
          </tr>)}</tbody>
        </table></div>}
      </details>}
    </>}
    {selected&&<ExercisePositions title={title(selected)} group={selected} onClose={()=>setSelected(undefined)}/>}
  </section>
}
