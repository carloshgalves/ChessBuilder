import {useEffect,useState} from 'react'
import {api} from './api'

type Theme={phase:string,topic:string,label:string,color:string,ply:number,engine_move?:string|null}
type Result={indexing:boolean,themes:Theme[]}
const phases:Record<string,string>={opening:'Abertura',middlegame:'Meio-jogo',endgame:'Finais'}
export default function GameThemes({gameId,onJump}:{gameId:number,onJump:(ply:number)=>void}){
 const [results,setResults]=useState<Result>(),[error,setError]=useState('')
 useEffect(()=>{
  const controller=new AbortController()
  let timer:ReturnType<typeof setTimeout>
  async function load(){
   try{
    const next=await api<Result>('/explorer/games/'+gameId+'/themes',{signal:controller.signal})
    if(controller.signal.aborted)return
    setResults(next)
    if(next.indexing)timer=setTimeout(load,1000)
   }catch(e){if(!controller.signal.aborted)setError(String(e))}
  }
  void load()
  return ()=>{controller.abort();clearTimeout(timer)}
 },[gameId])
 return <section className="panel">
  <h2>Temas desta partida</h2>
  {error&&<p role="alert">{error}</p>}
  {!results||results.indexing?<p role="status">Preparando os temas…</p>:!results.themes.length?<p>Nenhum tema identificado.</p>:null}
  {results&&Object.entries(phases).map(([phase,label])=>{
   const themes=results.themes.filter(t=>t.phase===phase)
   return themes.length>0&&<section key={phase}>
    <h3>{label}</h3>
    <ul>{themes.map(t=><li key={t.topic+t.color}>
     <button onClick={()=>onJump(t.ply)}>{Math.floor(t.ply/2)+1}{t.ply%2?'…':'.'} {t.label}</button>{' '}
     {t.engine_move&&<small>Sugestão · </small>}
     <a href={'?'+new URLSearchParams({page:'training',view:'themes',topic:t.topic,phase:t.phase})}>Buscar no acervo</a>
    </li>)}</ul>
   </section>
  })}
 </section>
}
