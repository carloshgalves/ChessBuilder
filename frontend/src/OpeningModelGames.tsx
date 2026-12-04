import {useEffect,useState} from 'react'
import {api} from './api'

type ModelGame={id:number,white:string,black:string,result:string,played_at:string|null,at_ply:number}
type Result={total:number,games:ModelGame[]}
const pageSize=50

export async function fetchOpeningModelGames(path:string[],offset:number){
 const position=await api<{fen:string}>('/opening-catalog/position',{method:'POST',body:JSON.stringify({path})})
 const params=new URLSearchParams({fen:position.fen,scope:'all',qualified:'true',limit:String(pageSize),offset:String(offset)})
 return api<Result>('/explorer/position?'+params)
}

export default function OpeningModelGames({path}:{path:string[]}){
 const [offset,setOffset]=useState(0),[result,setResult]=useState<Result>(),[error,setError]=useState(''),[loading,setLoading]=useState(true)
 useEffect(()=>{
  let active=true
  setLoading(true);setError('');setResult(undefined)
  fetchOpeningModelGames(path,offset).then(data=>{if(active)setResult(data)}).catch(e=>{if(active)setError(String(e))}).finally(()=>{if(active)setLoading(false)})
  return()=>{active=false}
 },[path,offset])
 return <div><h3>Partidas modelo da variante</h3>
  {loading?<p role="status">Buscando partidas nesta posição…</p>:error?<p role="alert">Não foi possível consultar as partidas: {error}</p>:result&&<>
   <p>{result.total} {result.total===1?'partida encontrada':'partidas encontradas'} nesta posição no acervo de campeões ou GMs.</p>
   {result.games.map(g=><p key={g.id}><a href={'?game='+g.id+'&ply='+g.at_ply+'&return_to='+encodeURIComponent('?page=repertoire')}>{g.white} × {g.black}</a> · {g.result} · {g.played_at?.slice(0,10)||'Data desconhecida'}</p>)}
   {result.total>pageSize&&<div className="toolbar"><button disabled={offset===0} onClick={()=>setOffset(n=>Math.max(0,n-pageSize))}>Partidas anteriores</button><span>{offset+1}–{Math.min(offset+pageSize,result.total)} de {result.total}</span><button disabled={offset+pageSize>=result.total} onClick={()=>setOffset(n=>n+pageSize)}>Próximas partidas</button></div>}
  </>}
 </div>
}
