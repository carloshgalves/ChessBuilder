import {useEffect,useState} from 'react'
import Board from './Board'
import PuzzleSession from './PuzzleSession'
import PositionExplorer from './PositionExplorer'
import OpeningModelGames,{commonPrefix,modelLineUrl,variantGroups} from './OpeningModelGames'
import {api} from './api'
type Edge={uci:string,san:string,to:string}
type Family={key:string,name:string,color:string,lines:number}
type Catalog={name:string,color:string,lines:{name:string,path:string[]}[],nodes:Record<string,{moves:Record<string,Edge>}>}
type Position={fen:string,sans:string[],legal_moves:string[],key:string}
type Repertoire={id:number,name:string,color:string}
const post=<T,>(path:string,body:object)=>api<T>('/opening-catalog'+path,{method:'POST',body:JSON.stringify(body)})
export default function OpeningCatalog({repertoires,onSaved,studyLines=false}:{repertoires:Repertoire[],onSaved:(id:number)=>Promise<void>,studyLines?:boolean}){
 const [initial]=useState(()=>new URLSearchParams(location.search))
 const [variant,setVariant]=useState('')
 const [families,setFamilies]=useState<Family[]>([]),[family,setFamily]=useState(()=>studyLines?initial.get('family')||'caro-kann':'caro-kann'),[catalog,setCatalog]=useState<Catalog>(),[pos,setPos]=useState<Position>(),[path,setPath]=useState<string[]>([]),[selected,setSelected]=useState(''),[promotions,setPromotions]=useState<string[]>([]),[busy,setBusy]=useState(false),[error,setError]=useState(''),[name,setName]=useState('Minha Caro-Kann'),[rid,setRid]=useState(0),[color,setColor]=useState('black'),[flipped,setFlipped]=useState(true),[message,setMessage]=useState(''),[practiceIds,setPracticeIds]=useState<number[]>([]),[practiceLine,setPracticeLine]=useState(''),[showExplorer,setShowExplorer]=useState(false)
 useEffect(()=>{void api<Family[]>('/opening-catalog').then(setFamilies).catch(e=>setError(String(e)))},[])
 useEffect(()=>{
  let active=true
  setBusy(true);setCatalog(undefined);setPos(undefined);setError('')
  async function load(){
   const c=await api<Catalog>('/opening-catalog/family/'+encodeURIComponent(family))
   const restore=studyLines&&initial.get('family')===family
   const chosen=restore?variantGroups(c.lines).find(v=>v.name===initial.get('variant')):undefined
   const saved=restore?initial.get('path')?.trim():''
   const next=studyLines?(saved?saved.split(/\s+/):chosen?.path||commonPrefix(c.lines.map(l=>l.path))):[]
   const p=await post<Position>('/position',{path:next})
   if(!active)return
   setCatalog(c);setPos(p);setVariant(chosen?.name||'');setPracticeLine('');setPath(next)
   setSelected('');setPromotions([]);setRid(0);setName('Meu repertório · '+c.name);setColor(c.color);setFlipped(c.color==='black')
  }
  load().catch(e=>{if(active)setError(String(e))}).finally(()=>{if(active)setBusy(false)})
  return()=>{active=false}
 },[family,studyLines,initial])
 useEffect(()=>{
  if(!studyLines||busy||!catalog||!pos)return
  const query=new URLSearchParams({page:'repertoire',view:'lines',family})
  if(variant)query.set('variant',variant)
  if(path.length)query.set('path',path.join(' '))
  history.replaceState(history.state,'','?'+query)
 },[studyLines,busy,catalog,pos,family,variant,path])
 async function run(fn:()=>Promise<void>){if(busy)return;setBusy(true);setError('');try{await fn()}catch(e){setError(String(e))}finally{setBusy(false)}}
 async function go(next:string[],nextVariant=variant){
  const p=await post<Position>('/position',{path:next})
  const anchor=catalog&&variantGroups(catalog.lines).find(v=>v.name===nextVariant)
  setVariant(anchor?.path.every((m,i)=>next[i]===m)?nextVariant:'')
  setPos(p);setPath(next);setSelected('');setPromotions([]);setMessage('')
 }
 function move(from:string,to:string){if(busy||!pos)return;const moves=pos.legal_moves.filter(m=>m.startsWith(from+to));if(moves.length>1){setPromotions(moves);return}if(moves.length===1)void run(()=>go([...path,moves[0]]))}
 function square(s:string){if(busy||!pos)return;if(selected&&pos.legal_moves.some(m=>m.startsWith(selected+s))){move(selected,s);return}setSelected(pos.legal_moves.some(m=>m.startsWith(s))?s:'');setPromotions([])}
 const edges=pos&&catalog?Object.values(catalog.nodes[pos.key]?.moves??{}):[]
 if(practiceIds.length)return <PuzzleSession ids={practiceIds} onExit={()=>setPracticeIds([])} onDone={()=>{setPracticeIds([]);setMessage('Série de aberturas concluída.')}}/>;
 return <div className="panel"><h2>{studyLines?'Partidas modelo por linha':'Catálogo de aberturas'}</h2><label>Abertura / defesa<select disabled={busy} value={family} onChange={e=>{setFamily(e.target.value)}}>{families.map(f=><option key={f.key} value={f.key}>{f.name} ({f.lines} linhas)</option>)}</select></label>{!studyLines&&<p>Linhas de referência disponíveis sem importar PGN. Explore a teoria ou jogue qualquer lance legal e salve sua própria linha.</p>}{error&&<p role="alert">{error}</p>}
 {catalog&&pos&&<div className="review-grid"><div><Board fen={pos.fen} flipped={flipped} legalMoves={pos.legal_moves} onSquare={square} onMove={move} selected={selected} targets={selected?pos.legal_moves.filter(m=>m.startsWith(selected)).map(m=>m.slice(2,4)):[]} last={path.length?[path.at(-1)!.slice(0,2),path.at(-1)!.slice(2,4)]:[]}/><div className="toolbar"><button disabled={busy||!path.length} onClick={()=>void run(()=>go([]))}>⏮ Início</button><button disabled={busy||!path.length} onClick={()=>void run(()=>go(path.slice(0,-1)))}>‹ Voltar lance</button><button onClick={()=>setFlipped(v=>!v)}>Inverter tabuleiro</button></div>{promotions.map(m=><button disabled={busy} key={m} onClick={()=>void run(()=>go([...path,m]))}>Promover: {m[4]}</button>)}</div>{studyLines?<OpeningModelGames family={family} familyName={catalog.name} variants={variantGroups(catalog.lines)} variant={variant} path={path} sans={pos.sans} busy={busy}
 branches={edges.filter(m=>catalog.lines.some(l=>path.every((u,i)=>l.path[i]===u)&&l.path[path.length]===m.uci))}
 onVariant={v=>void run(()=>go(v?.path||commonPrefix(catalog.lines.map(l=>l.path)),v?.name||''))}/>:<div><h3>Variantes principais</h3><div className="toolbar"><label>Treinar<select value={practiceLine} onChange={e=>{setPracticeLine(e.target.value)}}><option value="">Todas as variantes</option>{catalog.lines.map((l,i)=><option key={l.name} value={i}>{l.name}</option>)}</select></label><button disabled={busy} onClick={()=>void run(async()=>{const x=await post<{item_ids:number[]}>('/family/'+family+'/practice',{line:practiceLine===''?null:Number(practiceLine),color});setPracticeIds(x.item_ids)})}>Treinar no tabuleiro</button></div><label>Explorar linha<select disabled={busy} value="" onChange={e=>{if(e.target.value==='')return;const l=catalog.lines[Number(e.target.value)];if(l){setPracticeLine(e.target.value);void run(()=>go(l.path))}}}><option value="">Escolher variante</option>{catalog.lines.map((l,i)=><option key={l.name} value={i}>{l.name}</option>)}</select></label><div className="toolbar">{pos.sans.map((san,i)=><button key={i} disabled={busy} onClick={()=>void run(()=>go(path.slice(0,i+1)))}>{i%2===0?Math.floor(i/2)+1+'. ':''}{san}</button>)}</div><h3>Continuações do catálogo</h3>{edges.length?edges.map(m=><button key={m.uci} disabled={busy} onClick={()=>void run(()=>go([...path,m.uci]))}>{m.san}</button>):<p>Fim da linha cadastrada ou posição fora do catálogo. Você pode continuar no tabuleiro.</p>}
 <button disabled={busy||!path.length} onClick={()=>{
  const current=variantGroups(catalog.lines).find(v=>v.path.every((m,i)=>path[i]===m))
  location.assign(modelLineUrl(family,catalog.name,current?.name||'',path,pos.sans))
 }}>Ver partidas desta linha</button>
 <h3>Salvar linha no repertório pessoal</h3><label>Destino<select value={rid} onChange={e=>{const id=Number(e.target.value);setRid(id);const r=repertoires.find(x=>x.id===id);if(r){setName(r.name);setColor(r.color)}else{setName('Meu repertório · '+catalog.name);setColor(catalog.color)}}}><option value={0}>Novo repertório</option>{repertoires.map(r=><option key={r.id} value={r.id}>{r.name}</option>)}</select></label>{!rid&&<><label>Nome<input value={name} onChange={e=>setName(e.target.value)}/></label><label>Cor<select value={color} onChange={e=>setColor(e.target.value)}><option value="black">Pretas</option><option value="white">Brancas</option></select></label></>}
 <button disabled={busy||!path.length||!name.trim()} onClick={()=>void run(async()=>{const r=await post<{id:number}>('/save',{path,name,color,repertoire_id:rid||null});await onSaved(r.id);setRid(r.id);setMessage('Linha salva no repertório pessoal.')})}>Salvar linha</button>{message&&<p role="status">{message}</p>}</div>}</div>}{!studyLines&&pos&&<details onToggle={e=>setShowExplorer(e.currentTarget.open)}><summary>Frequências e resultados nesta posição</summary>{showExplorer&&<PositionExplorer initialFen={pos.fen} onNavigate={u=>{if(!busy&&pos.legal_moves.includes(u))void run(()=>go([...path,u]))}}/>}</details>}
 </div>
}
