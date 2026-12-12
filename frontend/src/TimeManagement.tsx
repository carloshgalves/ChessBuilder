import {useEffect,useState} from 'react'
import {api} from './api'
import {speedLabel} from './studyThemes'
import {elapsedText} from './ReplayComponents'
type Group={speed:string,moves:number,timed:number,explicit:number,estimated:number,clock_before_known:number,analysed:number,median_seconds:number|null,buckets:{bucket:string,moves:number,analysed:number,critical:number,critical_rate:number|null}[],slowest:{game_id:number,ply:number,san:string,elapsed_seconds:number,elapsed_source:string,loss_pp:number|null}[]}
type Report={matched_games:number,sample_games:number,games_with_time:number,groups:Group[]}
const labels:Record<string,string>={under30:'Menos de 30 s','30to60':'30–59 s','60to180':'1–3 min','180plus':'3 min ou mais'}
export default function TimeManagement({query,revision,clock}:{query:Record<string,string>,revision:number,clock:{mean_remaining_seconds:number|null,analysed_under_30s:number,critical_errors_under_30s:number}}){
 const [limit,setLimit]=useState('100')
 const [r,setR]=useState<Report>()
 const [busy,setBusy]=useState(false)
 const [error,setError]=useState('')
 const [request,setRequest]=useState<{search:string}>()
 const search=new URLSearchParams({...Object.fromEntries(Object.entries(query).filter(([,v])=>v).sort()),limit}).toString()

 useEffect(()=>{
  setRequest(undefined)
  setR(undefined)
  setBusy(false)
  setError('')
 },[search])

 useEffect(()=>{
  if(request?.search!==search)return
  const controller=new AbortController()
  const {signal}=controller
  setBusy(true)
  setError('')
  void api<Report>('/time-management?'+search,{signal}).then(data=>{
   if(!signal.aborted)setR(data)
  }).catch(e=>{
   if(!signal.aborted)setError(String(e))
  }).finally(()=>{
   if(!signal.aborted)setBusy(false)
  })
  return ()=>controller.abort()
 },[request,search,revision])

 return <div className="panel time-management"><h2>Gestão do tempo</h2><p>Tempo restante médio · {elapsedText(clock.mean_remaining_seconds)}</p>
 {clock.analysed_under_30s>0&&<p>Erros com até 30 s após o lance · {clock.critical_errors_under_30s}/{clock.analysed_under_30s}</p>}
 <p>Compare o tempo gasto e os erros pelo tempo disponível antes de jogar.</p><div className="toolbar"><label>Amostra<select value={limit} onChange={e=>setLimit(e.target.value)}>{[25,50,100,200].map(n=><option key={n} value={n}>{n} partidas</option>)}</select></label><button disabled={busy} onClick={()=>setRequest({search})}>{busy?'Calculando…':'Calcular relatório'}</button></div>{error&&<p role="alert">{error}</p>}{r&&<><p>{r.sample_games} de {r.matched_games} partidas · {r.games_with_time} com tempos disponíveis.</p>{!r.groups.length&&<p>Nenhum lance pessoal disponível.</p>}{r.groups.map(g=><section key={g.speed}><h3>{speedLabel(g.speed)}</h3><p>Mediana: {elapsedText(g.median_seconds)} · {g.timed}/{g.moves} lances com tempo ({g.explicit} registrados, {g.estimated} estimados) · {g.analysed} avaliados</p><div className="table-scroll"><table><thead><tr><th>Relógio anterior</th><th>Lances</th><th>Erros / avaliados</th><th>Taxa</th></tr></thead><tbody>{g.buckets.map(b=><tr key={b.bucket}><td>{labels[b.bucket]}</td><td>{b.moves}</td><td>{b.critical}/{b.analysed}</td><td>{b.critical_rate==null?'—':(100*b.critical_rate).toFixed(1)+'%'}{b.analysed>0&&b.analysed<20?' · amostra pequena':''}</td></tr>)}</tbody></table></div><p>{g.moves-g.clock_before_known} lances sem relógio anterior registrado.</p><h4>Lances com maior tempo gasto</h4>{g.slowest.map(m=><p key={m.game_id+':'+m.ply}><a href={'?game='+m.game_id+'&ply='+m.ply}>{m.san} · {elapsedText(m.elapsed_seconds)}{m.elapsed_source==='clock_delta'?' ≈':''}</a>{m.loss_pp!=null?' · perda '+m.loss_pp.toFixed(1)+' p.p.':''}</p>)}</section>)}<small>Amostra das partidas mais recentes. Um erro crítico reduz a chance estimada de vitória em pelo menos 10 pontos percentuais.</small></>}</div>}
