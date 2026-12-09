import {api} from './api'

export function watchStatsRevision(
 onChange:(revision:number, signal:AbortSignal)=>Promise<void>,
 onError:(message:string)=>void,
){
 const controller=new AbortController()
 const {signal}=controller
 let seen:number|undefined
 let running=false
 let failed=false

 async function check(){
  if(running||signal.aborted)return
  running=true
  try{
   const {revision}=await api<{revision:number}>('/dashboard/revision',{signal,cache:'no-store'})
   if(signal.aborted)return
   if(revision!==seen){
    await onChange(revision,signal)
    seen=revision
   }
   if(failed&&!signal.aborted)onError('')
   failed=false
  }catch(e){
   if(!signal.aborted){
    failed=true
    onError(String(e))
   }
  }finally{
   running=false
  }
 }

 function checkWhenVisible(){
  if(document.visibilityState==='visible')void check()
 }

 void check()
 const timer=window.setInterval(checkWhenVisible,15_000)
 document.addEventListener('visibilitychange',checkWhenVisible)
 return ()=>{
  controller.abort()
  window.clearInterval(timer)
  document.removeEventListener('visibilitychange',checkWhenVisible)
 }
}
