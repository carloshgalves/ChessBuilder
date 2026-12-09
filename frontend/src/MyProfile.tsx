import {useEffect,useState} from 'react'
import {api} from './api'
import {watchStatsRevision} from './statsRevision'
type Fed='fide'|'cbx'
type Tab=Fed|'lichess'|'chess.com'
type Ratings={standard:number|null,rapid:number|null,blitz:number|null,period:string,source:string}
type Result={event_id:number,title:string,name:string,url:string,rank:number|null,points:number|null,performance:number|null,rating_international:number|null,rating_national:number|null,rating_change?:number|null,projected_rating?:number|null}
type Federation={external_id:string|null,ratings:Ratings|null,fetched:string|null,results:Result[]}
type Account={id:number,username:string,modes:Record<string,{games:number,wins:number,draws:number,losses:number,last_rating:number|null,rating_date:string|null}>}
type Profile={name:string,fide:Federation,cbx:Federation,lichess:Account[],'chess.com':Account[],events:{id:number,title:string,name:string,federations:Fed[]}[]}
const labels:Record<Tab,string>={fide:'FIDE',cbx:'CBX',lichess:'Lichess','chess.com':'Chess.com'}
const modes:Record<string,string>={standard:'Clássico',classical:'Clássico',rapid:'Rápido',blitz:'Blitz',bullet:'Bullet',unknown:'Desconhecido'}
const send=<T,>(path:string,body:object,method='PUT')=>api<T>('/my-profile'+path,{method,body:JSON.stringify(body)})
const v=(n:number|null|undefined)=>n??'—'
export default function MyProfile(){
 const [p,setP]=useState<Profile>(),[tab,setTab]=useState<Tab>('fide'),[id,setId]=useState(''),[ratings,setRatings]=useState({standard:'',rapid:'',blitz:'',period:''}),[busy,setBusy]=useState(false),[error,setError]=useState('')
 const online=tab==='lichess'||tab==='chess.com'
 async function refresh(signal?:AbortSignal){
  const profile=await api<Profile>('/my-profile',{signal})
  if(!signal?.aborted)setP(profile)
 }
 useEffect(()=>{
  if(online)return watchStatsRevision((_,signal)=>refresh(signal),setError)
  const controller=new AbortController()
  void refresh(controller.signal).catch(e=>{
   if(!controller.signal.aborted)setError(String(e))
  })
  return ()=>controller.abort()
 },[online])
 useEffect(()=>{if(p&&(tab==='fide'||tab==='cbx')){setId(p[tab].external_id??'');const r=p[tab].ratings;setRatings({standard:String(r?.standard??''),rapid:String(r?.rapid??''),blitz:String(r?.blitz??''),period:r?.period??''})}},[p,tab])
 async function act(fn:()=>Promise<void>){if(busy)return;setBusy(true);setError('');try{await fn();await refresh()}catch(e){setError(String(e))}finally{setBusy(false)}}
 const fed=tab==='fide'||tab==='cbx'?p?.[tab]:undefined
 return <section><h1>Meu Perfil</h1><p>{p?.name} · ratings e resultados separados por plataforma.</p>{error&&<p role="alert">{error}</p>}<div className="toolbar" aria-label="Plataformas">{(Object.keys(labels) as Tab[]).map(t=><button key={t} aria-pressed={tab===t} disabled={busy} onClick={()=>setTab(t)}>{labels[t]}</button>)}</div>
 {fed&&(tab==='fide'||tab==='cbx')&&<><div className="panel"><h2>Identificação {labels[tab]}</h2><label>{labels[tab]} ID<input value={id} inputMode="numeric" onChange={e=>setId(e.target.value)}/></label><button disabled={busy||!id} onClick={()=>void act(async()=>{await send('/identity/'+tab,{external_id:id})})}>Salvar identidade</button>{tab==='fide'&&fed.external_id&&<><button disabled={busy} onClick={()=>void act(async()=>{await send('/ratings/fide',{},'POST')})}>Atualizar rating oficial</button><p><a href={'https://ratings.fide.com/profile/'+fed.external_id} target="_blank" rel="noreferrer">Perfil oficial FIDE</a> · <a href={'https://ratings.fide.com/profile/'+fed.external_id+'/calculations'} target="_blank" rel="noreferrer">Histórico oficial de cálculos e torneios</a></p></>}{tab==='cbx'&&<><p><a href="https://www.cbx.org.br/ListaRating.aspx" target="_blank" rel="noreferrer">Consultar rating no portal CBX</a> · informe os valores publicados e a data de referência.</p>{(['standard','rapid','blitz'] as const).map(k=><label key={k}>{modes[k]}<input type="number" value={ratings[k]} onChange={e=>setRatings(x=>({...x,[k]:e.target.value}))}/></label>)}<label>Data de referência<input type="date" value={ratings.period} onChange={e=>setRatings(x=>({...x,period:e.target.value}))}/></label><button disabled={busy||!fed.external_id||!ratings.period} onClick={()=>void act(async()=>{await send('/ratings/cbx',{standard:ratings.standard?Number(ratings.standard):null,rapid:ratings.rapid?Number(ratings.rapid):null,blitz:ratings.blitz?Number(ratings.blitz):null,period:ratings.period})})}>Salvar rating consultado</button></>}
 <div className="toolbar">{(['standard','rapid','blitz'] as const).map(k=><div className="panel" key={k}><small>{modes[k]}</small><h2>{v(fed.ratings?.[k])}</h2></div>)}</div><p>{fed.ratings?'Referência: '+fed.ratings.period+' · '+(fed.ratings.source==='manual'?'Registro manual':'Fonte oficial '+fed.ratings.source):'Nenhum rating registrado.'}</p></div>
 <div className="panel"><h2>Torneios presenciais vinculados</h2><p>Resultados registrados pelo Chess-Results. A classificação por federação é confirmada por você; não equivale à homologação automática.</p><table><thead><tr><th>Evento</th><th>Posição</th><th>Pontos</th><th>Entrada</th><th>Desempenho</th><th>Variação publicada</th></tr></thead><tbody>{fed.results.map(r=><tr key={r.event_id}><td><a href={r.url} target="_blank" rel="noreferrer">{r.title}</a></td><td>{v(r.rank)}</td><td>{v(r.points)}</td><td>{v(tab==='fide'?r.rating_international:r.rating_national)}</td><td>{v(r.performance)}</td><td>{tab==='fide'?v(r.rating_change):'—'}</td></tr>)}</tbody></table>{!fed.results.length&&<p>Nenhum resultado vinculado.</p>}</div>
 <div className="panel"><h2>Organizar resultados importados</h2><p>Marque seu participante no módulo Torneios e confirme quais federações são aplicáveis.</p>{p?.events.map(e=><div key={e.id}><strong>{e.title}</strong> · {e.name}<div className="toolbar">{(['fide','cbx'] as Fed[]).map(f=><button key={f} disabled={busy||(!p[f].external_id&&!e.federations.includes(f))} aria-pressed={e.federations.includes(f)} onClick={()=>void act(async()=>{await send('/results/'+e.id,{confirmed:true,federations:e.federations.includes(f)?e.federations.filter(x=>x!==f):[...e.federations,f]})})}>{e.federations.includes(f)?'Remover ': 'Vincular '}{labels[f]}</button>)}</div></div>)}<a href="?page=tournaments">Abrir torneios</a></div></>}
 {p&&(tab==='lichess'||tab==='chess.com')&&<div className="panel"><h2>{labels[tab]}</h2><p>Estatísticas das partidas importadas por conta; o último rating registrado na partida não é necessariamente o rating atual.</p>{p[tab].map(a=><div key={a.id}><h3><a href={tab==='lichess'?'https://lichess.org/@/'+encodeURIComponent(a.username):'https://www.chess.com/member/'+encodeURIComponent(a.username)} target="_blank" rel="noreferrer">{a.username}</a></h3><table><thead><tr><th>Ritmo</th><th>Último rating</th><th>Partidas</th><th>V</th><th>E</th><th>D</th></tr></thead><tbody>{Object.entries(a.modes).map(([m,s])=><tr key={m}><td>{modes[m]??m}</td><td>{v(s.last_rating)}{s.rating_date&&<small> · {s.rating_date.slice(0,10)}</small>}</td><td>{s.games}</td><td>{s.wins}</td><td>{s.draws}</td><td>{s.losses}</td></tr>)}</tbody></table></div>)}{!p[tab].length&&<p>Nenhuma conta importada.</p>}<a href="?page=import">Sincronizar contas</a></div>}
 </section>
}
