import {useEffect,useState} from 'react'
import {api} from './api'
import PuzzleSession from './PuzzleSession'

type Game={id:number,white:string,black:string,result:string,year:string|null,ply:number}
type Result={games:Game[],total:number,indexing:boolean}
const topics=[['any','Todos'],['pawns','Peões'],['minor','Peças menores'],['rooks','Torres'],['queens','Damas']]
const pageSize=20

export default function PhaseModelGames(){
 const [initial]=useState(()=>new URLSearchParams(location.search))
 const [offset,setOffset]=useState(()=>{const n=Number(initial.get('offset'));return Number.isSafeInteger(n)&&n>0?n:0})
 const [data,setData]=useState<Result>(),[error,setError]=useState('')
 const [busy,setBusy]=useState(false),[exercise,setExercise]=useState(0),[goal,setGoal]=useState(initial.get('goal')==='win'?'win':'draw')
 const [remote,setRemote]=useState(initial.get('remote')==='1')
 const [topic,setTopic]=useState(()=>{
  const key=initial.get('topic')
  return topics.find(([value])=>value===key)?.[0]??'any'
 })
 const params=new URLSearchParams({page:'endgames',view:'practice'})
 if(topic!=='any')params.set('topic',topic)
 if(offset)params.set('offset',String(offset))
 if(goal==='win')params.set('goal',goal)
 if(remote)params.set('remote','1')
 const origin='?'+params
 useEffect(()=>{history.replaceState(history.state,'',origin)},[origin])
 useEffect(()=>{
  const abort=new AbortController()
  const query=new URLSearchParams({phase:'endgame',topic,offset:String(offset),limit:String(pageSize),exercise:'true'})
  setData(undefined);setError('')
  let timer:ReturnType<typeof setTimeout>
  async function load(){
   try{
    const result=await api<Result>('/explorer/thematic-games?'+query,{signal:abort.signal})
    if(abort.signal.aborted)return
    setData(result)
    if(result.indexing)timer=setTimeout(()=>void load(),1500)
   }catch(e){if(!abort.signal.aborted)setError(String(e))}
  }
  void load()
  return ()=>{abort.abort();clearTimeout(timer)}
 },[offset,topic])
 async function practice(g:Game){
  if(busy)return
  setBusy(true);setError('')
  try{
   const result=await api<{item_id:number}>('/endgames/historical-prepare',{
    method:'POST',body:JSON.stringify({game_id:g.id,ply:g.ply,goal,remote}),
   })
   setExercise(result.item_id)
  }catch(e){setError(String(e))}
  finally{setBusy(false)}
 }
 if(exercise)return <PuzzleSession ids={[exercise]} exitLabel="Treinar finais de partidas" onExit={()=>setExercise(0)} onDone={()=>setExercise(0)}/>
 return <div className="panel">
  <h2>Exercícios com posições de campeões e GMs</h2>
  <div className="toolbar">
   <label>Tipo de final<select value={topic} onChange={e=>{setTopic(e.target.value);setOffset(0)}}>{topics.map(([key,label])=><option key={key} value={key}>{label}</option>)}</select></label>
   <label>Objetivo sem tablebase<select value={goal} onChange={e=>setGoal(e.target.value)}><option value="draw">Empatar ou vencer</option><option value="win">Vencer</option></select></label>
   <label className="checkbox-option"><input type="checkbox" checked={remote} onChange={e=>setRemote(e.target.checked)}/> Consultar tablebase online</label>
  </div>
  {error&&<p role="alert">{error}</p>}
  {!data&&!error&&<p role="status">Buscando posições…</p>}
  {data?.indexing&&<p role="status">Preparando o acervo local…</p>}
  {data&&!data.indexing&&!data.games.length&&<p>Nenhuma posição encontrada.</p>}
  {data?.games.map(g=><p key={g.id}>
   <a href={'?'+new URLSearchParams({game:String(g.id),ply:String(g.ply),return_to:origin})}>{g.white} × {g.black}</a> · {g.result}{g.year&&' · '+g.year}{' '}
   <button disabled={busy} onClick={()=>void practice(g)}>Praticar posição</button>
  </p>)}
  {data&&(offset>0||data.total>pageSize)&&<div className="toolbar">
   <button disabled={!offset} onClick={()=>setOffset(n=>Math.max(0,n-pageSize))}>Anteriores</button>
   <span>{offset+1}–{offset+data.games.length}</span>
   <button disabled={offset+pageSize>=data.total} onClick={()=>setOffset(n=>n+pageSize)}>Próximas</button>
  </div>}
 </div>
}
