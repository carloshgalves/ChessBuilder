import {useEffect, useState, type ReactNode} from 'react'
import {api} from './api'

type State = {active:boolean}

export function StartCompetition(){
 return <section className="panel">
  <h2>Jogo competitivo</h2>
  <p>Declare o início da partida para suspender o acesso ao estudo e às análises em todas as abas. Salve seu trabalho antes de começar.</p>
  <button onClick={()=>window.dispatchEvent(new Event('competition-start'))}>Iniciar partida competitiva</button>
 </section>
}

export function CompetitionGuard({children,administrative}:{children:ReactNode,administrative:boolean}){
 const [active,setActive]=useState<boolean>()
 const [error,setError]=useState(false)
 useEffect(()=>{
  let live=true, pending=false, revision=0
  async function update(value?:boolean){
   if(pending)return
   const writing=value!==undefined
   if(writing)pending=true
   const seq=++revision
   try{
    const state=await api<State>('/competition',writing?{method:'PUT',body:JSON.stringify({active:value})}:{})
    if(!live||seq!==revision)return
    setActive(state.active)
    setError(false)
    if(writing){try{localStorage.setItem('cb.competition',String(Date.now()))}catch{/* polling still active */}}
   }catch{if(live&&seq===revision)setError(true)}
   finally{if(writing)pending=false}
  }
  const start=()=>void update(true)
  const finish=()=>void update(false)
  const refresh=()=>void update()
  const changed=(e:StorageEvent)=>{if(e.key==='cb.competition')refresh()}
  window.addEventListener('competition-start',start)
  window.addEventListener('competition-end',finish)
  window.addEventListener('storage',changed)
  window.addEventListener('pageshow',refresh)
  window.addEventListener('focus',refresh)
  const timer=setInterval(refresh,5000)
  refresh()
  return ()=>{
   live=false
   clearInterval(timer)
   window.removeEventListener('competition-start',start)
   window.removeEventListener('competition-end',finish)
   window.removeEventListener('storage',changed)
   window.removeEventListener('pageshow',refresh)
   window.removeEventListener('focus',refresh)
  }
 },[])
 if(error)return <section role="alert">Não foi possível confirmar o estado da partida. <button onClick={()=>location.reload()}>Tentar novamente</button></section>
 if(active===undefined)return <section>Verificando partida…</section>
 if(!active)return children
 return <><section className="panel">
  <h1>Partida competitiva em curso</h1>
  <p>O estudo, as recomendações e as análises estão suspensos até o fim da partida.</p>
  <button onClick={()=>window.dispatchEvent(new Event('competition-end'))}>Encerrei a partida</button>
 </section>{administrative&&children}</>
}
