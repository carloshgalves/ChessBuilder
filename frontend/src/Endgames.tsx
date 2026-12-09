import {useEffect,useRef,useState} from 'react'
import Board from './Board'
import PuzzleSession from './PuzzleSession'
import ThematicGames from './ThematicGames'
import PhaseModelGames from './PhaseModelGames'
import {api} from './api'
type Entry={key:string,title:string,fen:string,goal:string,difficulty:number,theory:string,variants:string[],category:string,topic:string}
type Prepared={item_id:number,objective:string,evaluation:{source:string,wdl:number,dtz:number|null,effective:number|null}|null}
const categories=[['mates','Xeque-mates','♚','Dama, torre, duas torres, dois bispos e bispo + cavalo'],['pawns','Peões','♟','Oposição, casas-chave, zugzwang e promoção'],['minor','Peças menores','♞','Bispos, cavalos e peões'],['rooks','Torres','♜','Lucena, Philidor, torre contra peão'],['queens','Damas','♛','Dama contra torre ou peão']]
const views=[
 ['theory','Posições teóricas','?page=endgames'],
 ['models','Exemplos de finais','?page=endgames&view=models'],
 ['practice','Treinar finais de partidas','?page=endgames&view=practice'],
] as const

export default function Endgames(){
 const selected=new URLSearchParams(location.search).get('view')
 const view=selected==='models'||selected==='practice'?selected:'theory'
 return <section className="endgame-home">
  <h1>Treinamento de finais</h1>
  <nav className="toolbar section-nav" aria-label="Treinamento de finais">
   {views.map(([key,label,href])=><a key={key} href={href} aria-current={view===key?'page':undefined}>{label}</a>)}
  </nav>
  {view==='models'?<ThematicGames mode="endgame"/>:view==='practice'?<PhaseModelGames/>:<EndgameTheory/>}
 </section>
}

function EndgameTheory(){
 const [list,setList]=useState<Entry[]>([])
 const [category,setCategory]=useState(()=>sessionStorage.getItem('cb.endgames.category')||'')
 const [topic,setTopic]=useState(()=>sessionStorage.getItem('cb.endgames.topic')||'')
 const [remote,setRemote]=useState(false),[count,setCount]=useState(5),[ids,setIds]=useState<number[]>([])
 const [error,setError]=useState(''),[busy,setBusy]=useState(false),[done,setDone]=useState(false)
 const [guess,setGuess]=useState(''),[recognition,setRecognition]=useState('')
 const lock=useRef(false)
 useEffect(()=>{let live=true;api<Entry[]>('/endgames/catalog').then(x=>{if(live)setList(x)}).catch(e=>{if(live)setError(String(e))});return()=>{live=false}},[])
 useEffect(()=>{sessionStorage.setItem('cb.endgames.category',category);sessionStorage.setItem('cb.endgames.topic',topic)},[category,topic])
 const topics=list.filter(e=>e.category===category)
 const entry=topics.find(e=>e.topic===topic)
 const post=<T,>(path:string,body:object)=>api<T>('/endgames/'+path,{method:'POST',body:JSON.stringify(body)})
 async function run(fn:()=>Promise<void>){
  if(lock.current)return
  lock.current=true;setBusy(true);setError('')
  try{await fn()}catch(e){setError(String(e))}finally{lock.current=false;setBusy(false)}
 }
 async function start(){
  if(!entry)return
  const selected=topics.filter(e=>e.topic===topic)
  const exercises:number[]=[]
  for(let variant=0;variant<4&&exercises.length<count;variant++){
   for(const e of selected){
    const x=await post<Prepared>('prepare',{key:e.key,variant,remote})
    if(!exercises.includes(x.item_id))exercises.push(x.item_id)
    if(exercises.length>=count)break
   }
  }
  setDone(false);setIds(exercises)
 }
 if(ids.length)return <PuzzleSession ids={ids} exitLabel="Finais" onExit={()=>setIds([])} onDone={()=>{setIds([]);setDone(true)}}/>

 return <>
  <p>Escolha um tipo de final e jogue até alcançar o objetivo. Com tablebases, lances que abandonam uma vitória ou empate são marcados e podem ser repetidos.</p>
  {error&&<p role="alert">{error}</p>}
  {done&&<p role="status">Série concluída. Escolha outra série ou repita o tema.</p>}
  <div className="puzzle-layout">
   <div className="puzzle-board"><Board fen={entry?.fen} flipped={entry?.fen.split(' ')[1]==='b'}/></div>
   <div className="panel puzzle-side">
    <h2>{categories.find(c=>c[0]===category)?.[1]||'Finais'}</h2>
    {!category?<div className="endgame-topic-list">
     {categories.map(([key,name,icon,description])=><button className="theme-card" key={key} disabled={!list.some(e=>e.category===key)} onClick={()=>{setCategory(key);setTopic('');setRecognition('');setDone(false)}}>
      <span className="theme-glyph">{icon}</span><span><strong>{name}</strong><small>{description}</small></span>
     </button>)}
    </div>:<>
     <button onClick={()=>{setCategory('');setTopic('');setDone(false)}}>← Categorias</button>
     <div className="endgame-topic-list">
      {topics.filter((e,i)=>topics.findIndex(t=>t.topic===e.topic)===i).map(e=>
       <button key={e.key} className="theme-card" aria-pressed={topic===e.topic} disabled={busy} onClick={()=>{setTopic(e.topic);setGuess('');setRecognition('');setDone(false)}}>
        <span><strong>{e.title}</strong><small>{topics.filter(t=>t.topic===e.topic).length*4} posições e variantes · nível {e.difficulty}</small></span>
       </button>)}
     </div>
     {entry&&<>
      <p>{entry.theory}</p>
      <label>Posições por série<select value={count} onChange={e=>setCount(+e.target.value)}>{[1,3,5,8].map(n=><option key={n}>{n}</option>)}</select></label>
      <label className="checkbox-option"><input type="checkbox" checked={remote} onChange={e=>setRemote(e.target.checked)}/> Consultar tablebases online se necessário</label>
      <button className="puzzle-next" disabled={busy} onClick={()=>void run(start)}>{busy?'Preparando série…':'Iniciar treinamento'}</button>
      <details>
       <summary>Reconhecer o resultado teórico</summary>
       <select aria-label="Resultado previsto" value={guess} onChange={e=>setGuess(e.target.value)}><option value="">Escolher</option><option value="1">Vitória</option><option value="0">Empate</option><option value="-1">Derrota</option></select>
       <button disabled={busy||!guess} onClick={()=>void run(async()=>{
        const x=await post<{graded:boolean,correct?:boolean}>('recognize',{key:entry.key,variant:0,remote,guess:Number(guess)})
        setRecognition(x.graded?(x.correct?'Correto.':'Resultado incorreto.'):'Sem tablebase exata; não pontuado.')
       })}>Responder</button>
       {recognition&&<p role="status">{recognition}</p>}
      </details>
     </>}
    </>}
   </div>
  </div>
 </>
}
