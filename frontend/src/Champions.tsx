import {useState} from 'react'
export type Champion={slug:string,name:string,reign:string,category:string,source:string,corpus_id:number|null,imported:number}
export default function Champions({rows,onSelect,selected}:{rows:Champion[],onSelect:(id:number)=>void,selected:string}){
 const [filter,setFilter]=useState('')
 return <div className="panel champions-panel"><h2>Campeões mundiais</h2><p>Partidas de carreira, agrupadas por jogador. {rows.filter(x=>x.imported>0).length}/{rows.length} coleções com partidas locais.</p><input aria-label="Buscar campeão" placeholder="Buscar campeão" value={filter} onChange={e=>setFilter(e.target.value)}/><div className="champion-grid">{rows.filter(x=>x.name.toLowerCase().includes(filter.toLowerCase())).map(x=><article className={'champion-card'+(String(x.corpus_id)===selected?' selected':'')} key={x.slug}><small>{x.category==='classical'?'Linhagem clássica':'FIDE · cisão'}</small><h3>{x.name}</h3><p>{x.reign}</p><div className="toolbar"><span>{x.imported.toLocaleString('pt-BR')} partidas locais</span><button disabled={!x.imported||x.corpus_id==null} onClick={()=>onSelect(x.corpus_id!)}>Ver partidas</button></div></article>)}</div></div>
}
