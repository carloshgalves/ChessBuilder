import {gameDate,gameZone} from './gameDate'
import {useEffect,useState} from 'react'
import {api} from './api'
import PositionExplorer from './PositionExplorer'
import Review from './Review'
import ResponsiveTable from './ResponsiveTable'
import {reviewReturn} from './navigation'
export type Game={id:number,source:string,played_at:string|null,date_uncertain?:number,speed:string|null,white:string,black:string,white_rating:number|null,black_rating:number|null,result:string,player_color:string|null,opening:string|null,eco:string|null,analysis_status?:string|null}
type Account={id:number,source:string,username:string}
const analysisStatus:Record<string,string>={
 unanalysed:'Sem análise',queued:'Na fila',running:'Analisando',partial:'Parcial',
 done:'Concluída',failed:'Falhou',no_moves:'Sem lances'
}
export default function Library(){const [accounts,setAccounts]=useState<Account[]>([]),[games,setGames]=useState<Game[]>([]),[filters,setFilters]=useState<Record<string,string>>({source:'nonhistorical'}),[offset,setOffset]=useState(0),[syncRevision,setSyncRevision]=useState(0),[error,setError]=useState(''),[accountError,setAccountError]=useState(''),[loading,setLoading]=useState(true),[id,setId]=useState<number|null>(()=>{const value=new URLSearchParams(location.search).get('game');return value?Number(value):null});
useEffect(()=>{const listener=()=>setSyncRevision(v=>v+1);window.addEventListener('ktk:new-games',listener);return()=>window.removeEventListener('ktk:new-games',listener)},[]);
useEffect(()=>{
 const controller=new AbortController()
 const q=new URLSearchParams({tz:gameZone(),limit:'50',offset:String(offset)})
 Object.entries(filters).forEach(([key,value])=>{if(value)q.set(key,value)})
 setLoading(true)
 setError('')
 void api<Game[]>('/games?'+q,{signal:controller.signal})
  .then(items=>{if(!controller.signal.aborted)setGames(items)})
  .catch(e=>{if(!controller.signal.aborted)setError(e instanceof Error?e.message:String(e))})
  .finally(()=>{if(!controller.signal.aborted)setLoading(false)})
 return ()=>controller.abort()
},[offset,filters,syncRevision]);
useEffect(()=>{void api<Account[]>('/accounts').then(setAccounts).catch(e=>setAccountError(String(e)))},[]);
const set=(k:string,v:string)=>{setFilters(f=>({...f,[k]:v}));setOffset(0)};
if(id){const destination=reviewReturn(location.search);return <Review id={id} backLabel={destination?.label||(new URLSearchParams(location.search).get('from')==='historical'?'História':'Partidas')} onBack={()=>{const q=new URLSearchParams(location.search);if(destination){location.assign(destination.search);return}if(q.get('from')==='historical'){const c=q.get('corpus');location.assign('?page=historical&kind='+encodeURIComponent(q.get('kind')||'champions')+(c?'&corpus='+encodeURIComponent(c):''));return}setId(null);history.replaceState(null,'',location.pathname+'?page=library')}}/>;}
return <section className="library-workspace"><div className="section-intro"><div><h1>Partidas</h1><p>Filtre e revise seu histórico.</p></div><a href="?page=historical">Acervo histórico →</a></div><details><summary>Pesquisar posição nas minhas partidas</summary><PositionExplorer/></details><div className="toolbar library-filters"><select aria-label="Conta" value={filters.account_id||""} onChange={e=>set("account_id",e.target.value)}><option value="">Todas as contas</option>{accounts.map(a=><option key={a.id} value={a.id}>{a.username} · {a.source}</option>)}</select>{Object.entries({source:['nonhistorical','chess.com','lichess','pgn','historical','bot','otb'],speed:['bullet','blitz','rapid','classical'],color:['white','black'],result:['1-0','0-1','1/2-1/2'],status:['unanalysed','queued','running','partial','done','failed','no_moves']}).map(([key,options])=><select key={key} aria-label={key} value={filters[key]||''} onChange={e=>set(key,e.target.value)}><option value="">{({source:'Origem',speed:'Ritmo',color:'Cor',result:'Resultado',status:'Análise'} as Record<string,string>)[key]}</option>{options.map(o=><option key={o} value={o}>{({nonhistorical:"Sem acervo histórico",historical:"Acervo histórico",rapid:"Rápida",classical:"Clássica",white:"Brancas",black:"Pretas",unanalysed:"Sem análise",done:"Concluída",partial:"Parcial",no_moves:"Sem lances"} as Record<string,string>)[o]||o}</option>)}</select>)}<input placeholder="Jogador" aria-label="Jogador" value={filters.search||''} onChange={e=>set('search',e.target.value)}/><input placeholder="Abertura / ECO" aria-label="Abertura" value={filters.opening||''} onChange={e=>set('opening',e.target.value)}/><label>De<input type="date" value={filters.start||''} onChange={e=>set('start',e.target.value)}/></label><label>Até<input type="date" value={filters.end||''} onChange={e=>set('end',e.target.value)}/></label></div>{accountError&&<p role="alert">{accountError}</p>}<div className="panel game-table">
 {loading&&<p role="status">Carregando partidas…</p>}
 {error&&<div>
  <p role="alert">{error}</p>
  <button onClick={()=>setSyncRevision(value=>value+1)}>Tentar novamente</button>
 </div>}
 {!loading&&!error&&(games.length>0?<ResponsiveTable
  columns={['Brancas','Pretas','Resultado','Análise','Data ('+gameZone()+')','Ritmo','Abertura']}
  rows={games.map(g=>({key:g.id,cells:[
   <>{g.white}{g.white_rating==null?'':' '+g.white_rating}</>,
   <>{g.black}{g.black_rating==null?'':' '+g.black_rating}</>,
   g.result,
   <div className="game-review-action">
    <button aria-label={'Revisar partida: '+g.white+' × '+g.black+' · '+g.result}
     onClick={()=>{history.replaceState(null,'',location.pathname+'?game='+g.id);setId(g.id)}}>Revisar</button>
    {g.analysis_status&&analysisStatus[g.analysis_status]&&<small>{analysisStatus[g.analysis_status]}</small>}
   </div>,
   gameDate(g),g.speed||'—',[g.eco,g.opening||'—'].filter(Boolean).join(' ')
  ]}))}
 />:<p>Nenhuma partida encontrada.</p>)}
</div><div className="toolbar"><button disabled={loading||Boolean(error)||!offset} onClick={()=>setOffset(o=>o-50)}>Anterior</button><button disabled={loading||Boolean(error)||games.length<50} onClick={()=>setOffset(o=>o+50)}>Próxima</button></div></section>}
