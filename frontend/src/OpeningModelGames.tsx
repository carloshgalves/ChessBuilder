type CatalogLine={name:string,path:string[]}
export type Variant={name:string,path:string[]}

export function commonPrefix(paths:string[][]):string[]{
 const [first=[]]=paths
 let end=0
 while(end<first.length&&paths.every(p=>p[end]===first[end]))end++
 return first.slice(0,end)
}

export function variantGroups(lines:CatalogLine[]):Variant[]{
 const grouped=new Map<string,string[][]>()
 for(const line of lines){
  const name=line.name.split(' — ')[0]
  const group=grouped.get(name)||[]
  group.push(line.path)
  grouped.set(name,group)
 }
 return Array.from(grouped,([key,paths])=>{
  // Stop at the branch point, before any example continuation attached to the variant.
  const prefix=commonPrefix(paths)
  const others=Array.from(grouped).filter(([other])=>other!==key).flatMap(([,moves])=>moves)
  const shared=others.reduce((depth,other)=>Math.max(depth,commonPrefix([prefix,other]).length),0)
  const path=paths.length>1||!others.length?prefix:prefix.slice(0,shared+1)
  return {name:key==='Avanço'?'Variante do Avanço':key,path}
 })
}

export function moveLabel(san:string,ply:number){
 return Math.floor(ply/2)+1+(ply%2?'… ':'. ')+san
}

export function modelLineUrl(family:string,familyName:string,variant:string,path:string[],sans:string[]){
 const moves=sans.map((san,i)=>i%2?san:moveLabel(san,i)).join(' ')
 const line=[familyName,variant,moves].filter(Boolean).join(' · ')
 const query=new URLSearchParams({page:'repertoire',view:'models',family,path:path.join(' '),line})
 if(variant)query.set('variant',variant)
 return '?'+query
}

export function editModelLineUrl(search:string){
 const current=new URLSearchParams(search), next=new URLSearchParams({page:'repertoire',view:'lines'})
 for(const key of ['family','variant','path']){
  const value=current.get(key)
  if(value)next.set(key,value)
 }
 return '?'+next
}

type Props={
 family:string,familyName:string,variants:Variant[],variant:string,path:string[],sans:string[],
 branches:{uci:string,san:string}[],busy:boolean,onVariant:(variant:Variant|undefined)=>void
}
export default function OpeningModelGames({family,familyName,variants,variant,path,sans,branches,busy,onVariant}:Props){
 return <div>
  <label>Variante<select disabled={busy} value={variant} onChange={e=>onVariant(variants.find(v=>v.name===e.target.value))}>
   <option value="">Todas as variantes</option>{variants.map(v=><option key={v.name}>{v.name}</option>)}
  </select></label>
  {sans.length>0&&<p>{sans.map((san,i)=>i%2?san:moveLabel(san,i)).join(' ')}</p>}
  {branches.length>0&&<><h3>Escolha a continuação</h3><div className="toolbar">
   {branches.map(({uci,san})=><button key={uci} disabled={busy} onClick={()=>location.assign(modelLineUrl(family,familyName,variant,[...path,uci],[...sans,san]))}>{moveLabel(san,path.length)}</button>)}
  </div></>}
  <p>Você também pode jogar uma sequência no tabuleiro.</p>
  <button className="primary-action" disabled={busy||!path.length} onClick={()=>location.assign(modelLineUrl(family,familyName,variant,path,sans))}>Ver partidas desta linha</button>
 </div>
}
