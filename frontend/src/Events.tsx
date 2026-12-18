import {useEffect,useMemo,useState} from 'react'
import {api} from './api'
import './events.css'
type Edition={key:string,kind:string,label:string,year:number,url:string,section:string,format:string,boards:number|null,results_url?:string,imported?:number,preparing_count?:number,available?:boolean}
type Stats={games:number,points:number,wins:number,draws:number,losses:number,performance:number|null,performance_games:number,rated_games:number,rating_delta_k1:number|null,average_rating:number|null}
type Player=Stats&{id:string,name:string,team:string|null,country?:string|null}
type Team=Stats&{official?:{rank:number,name:string,federation:string,matches:number|null,match_points:number|null,board_points:number|null,tie_break:number|null,wins:number|null,draws:number|null,losses:number|null},name:string,matches:number,complete_matches:number,match_points:number,match_wins:number,match_draws:number,match_losses:number}
type Game={id:number,white:string,black:string,white_rating:number|null,black_rating:number|null,white_team:string|null,black_team:string|null,white_fide:string|null,black_fide:string|null,round_label:string,result:string,played_at:string|null,opening:string|null,playable:boolean}
type Match={round:number|null,a:string,b:string,score_a:number,score_b:number,games:number,complete:boolean,leader:string|null,game_ids:number[]}
type Detail={phase?:string,phases?:{id:string,label:string,games:number}[],publication?:{coverage:string,round_count:number,game_count:number},event:Edition,games:Game[],players:Player[],teams:Team[],matches:Match[]}
type EventKind='world'|'cup'|'candidates'|'olympiad'
type EventCollection={id:number,edition:string,kind:string,imported:number}
const eventTitles:Record<EventKind,string>={
 world:'Campeonatos Mundiais',cup:'Copa do Mundo',candidates:'Torneio de Candidatos',olympiad:'Olimpíadas',
}
function setEdition(edition:string){
 const params=new URLSearchParams(location.search)
 if(edition)params.set('edition',edition)
 else params.delete('edition')
 for(const key of ['tab','phase','round','first','second','participant'])params.delete(key)
 history.replaceState(history.state,'','?'+params)
}
const num=(n:number|null|undefined)=>n==null?'—':n.toLocaleString('pt-BR',{maximumFractionDigits:1})
const countryLabels:Record<string,string>={Brazil:'Brasil',Spain:'Espanha',China:'China',India:'Índia',England:'Inglaterra','United States':'Estados Unidos',Argentina:'Argentina',France:'França',Germany:'Alemanha',Russia:'Rússia',Ukraine:'Ucrânia',Norway:'Noruega',Portugal:'Portugal',Netherlands:'Países Baixos',Poland:'Polônia',Armenia:'Armênia',Azerbaijan:'Azerbaijão',Uzbekistan:'Uzbequistão',Iran:'Irã',Hungary:'Hungria',Romania:'Romênia',Serbia:'Sérvia',Czechia:'Tchéquia',Switzerland:'Suíça',Canada:'Canadá',Turkey:'Turquia',Georgia:'Geórgia',Israel:'Israel',Austria:'Áustria',Slovenia:'Eslovênia',Bulgaria:'Bulgária',Croatia:'Croácia',Denmark:'Dinamarca',Sweden:'Suécia',Chile:'Chile',Colombia:'Colômbia',Mexico:'México',Paraguay:'Paraguai',Egypt:'Egito','South Africa':'África do Sul',Australia:'Austrália','New Zealand':'Nova Zelândia',Philippines:'Filipinas',FIDE:'FIDE (bandeira neutra)'}
const countryLabel=(country:string)=>country==='__unknown'?'Federação não identificada':countryLabels[country]||country
const playerCountry=(p:Player)=>p.country||'__unknown'
const searchKey=(value:string)=>value.normalize('NFD').replace(/[\u0300-\u036f]/g,'').toLowerCase().replace(/[^\p{L}\p{N}]+/gu,' ').trim()
const nameMatches=(name:string,query:string)=>searchKey(query).split(' ').every(word=>searchKey(name).includes(word))
const key=(m:Match)=>[m.round,m.a,m.b].join('|')
const playerId=(g:Game,color:'white'|'black')=>g[color+'_fide' as 'white_fide'|'black_fide']||g[color].toLowerCase()
function CrossCell({detail,p,q,open}:{detail:Detail,p:Player,q:Player,open:()=>void}){
 if(p.id===q.id)return <>—</>
 const meetings=detail.games.filter(g=>[p,q].every(x=>playerId(g,'white')===x.id||playerId(g,'black')===x.id))
 if(!meetings.length)return <>·</>
 const results=meetings.map(g=>{
   if(g.result==='1/2-1/2')return '½'
   if(!['1-0','0-1'].includes(g.result))return '?'
   return (g.result==='1-0')===(playerId(g,'white')===p.id)?'1':'0'
 }).join(' ')
 return <button className="event-name" aria-label={`Confronto ${p.name} × ${q.name} · ${results}`} onClick={open}>{results}</button>
}
function gamesReturn(search:string){
 const params=new URLSearchParams(search)
 if(!params.has('tab'))params.set('tab','games')
 return '?'+params
}
function GameList({games,search}:{games:Game[],search:string}){const [offset,setOffset]=useState(0);useEffect(()=>setOffset(0),[games]);return <div className="event-table-wrap"><table className="event-table"><thead><tr><th>Rodada</th><th>Brancas</th><th>Resultado</th><th>Pretas</th><th>Abertura</th><th/></tr></thead><tbody>{games.slice(offset,offset+50).map(g=><tr key={g.id}><td>{g.round_label}</td><td>{g.white}<small>{g.white_rating??'—'} {g.white_team&&' · '+g.white_team}</small></td><td className="event-result">{g.result}</td><td>{g.black}<small>{g.black_rating??'—'} {g.black_team&&' · '+g.black_team}</small></td><td>{g.opening||'—'}</td><td>{g.playable?<a className="event-action" href={'?'+new URLSearchParams({game:String(g.id),return_to:gamesReturn(search)})}>Ver partida</a>:<small>Sem lances</small>}</td></tr>)}</tbody></table>{!games.length&&<p>Nenhuma partida neste recorte.</p>}<div className="toolbar"><button disabled={!offset} onClick={()=>setOffset(x=>Math.max(0,x-50))}>Anterior</button><span>{games.length?offset+1:0}–{Math.min(offset+50,games.length)} de {games.length}</span><button disabled={offset+50>=games.length} onClick={()=>setOffset(x=>x+50)}>Próxima</button></div></div>}
function StatCards({s}:{s:Stats}){return <div className="event-stats">{[['Partidas',s.games],['Pontos',s.points],['Vitórias',s.wins],['Empates',s.draws],['Derrotas',s.losses],['Performance estimada',s.performance]].map(([label,value])=><div className="panel stat" key={String(label)}><small>{label}</small><strong>{num(value as number|null)}</strong></div>)}</div>}
function PlayerTable({players,onPlayer,k}:{players:Player[],onPlayer:(p:Player)=>void,k:number}){return <div className="event-table-wrap"><table className="event-table"><thead><tr><th>Jogador</th><th>País / federação</th><th>Pts</th><th>J</th><th>V</th><th>E</th><th>D</th><th>Rating médio</th><th>Perf.</th><th>Δ estimado (K={k})</th></tr></thead><tbody>{players.map(p=><tr key={(p.team||'')+'|'+p.id}><td><button className="event-name" onClick={()=>onPlayer(p)}>{p.name}</button>{p.team&&<small>{p.team}</small>}</td><td>{countryLabel(playerCountry(p))}</td><td><strong>{num(p.points)}</strong></td><td>{p.games}</td><td>{p.wins}</td><td>{p.draws}</td><td>{p.losses}</td><td>{num(p.average_rating)}</td><td>{num(p.performance)}<small>{p.performance_games} avaliáveis</small></td><td>{num(p.rating_delta_k1==null?null:p.rating_delta_k1*k)}</td></tr>)}</tbody></table></div>}
function MatchCard({m,onClick,team}:{m:Match,onClick:()=>void,team?:boolean}){return <div className="event-match"><div className={m.leader===m.a?'event-leading':''}><span>{m.a}</span><strong>{num(m.score_a)}</strong></div><div className={m.leader===m.b?'event-leading':''}><span>{m.b}</span><strong>{num(m.score_b)}</strong></div><small>{m.games} partidas{team&&!m.complete?' · cobertura parcial':''}</small><button onClick={onClick}>Ver partidas da rodada</button></div>}
function CupBracket({matches,onMatch,filtered=false}:{matches:Match[],onMatch:(m:Match)=>void,filtered?:boolean}){
 const allStages=Array.from(new Set(matches.map(m=>m.round)))
 const [lastOnly,setLastOnly]=useState(!filtered)
 const stages=lastOnly&&allStages.length>4?allStages.slice(-4):allStages
 const columns=stages.map(rd=>matches.filter(m=>m.round===rd))
 const width=270,height=150,max=Math.max(1,...columns.map(xs=>xs.length)),canvasHeight=64+max*height
 const boxes=columns.map((xs,i)=>xs.map((m,j)=>({m,x:12+i*width,y:52+((j+.5)*max/Math.max(1,xs.length)-.5)*height})))
 const connections=boxes.flatMap((xs,i)=>i===boxes.length-1?[]:xs.flatMap(b=>{
   if(b.m.round==null||stages[i+1]==null||Number(stages[i+1])!==b.m.round+1)return []
   return boxes[i+1].filter(n=>[n.m.a,n.m.b].some(name=>name===b.m.a||name===b.m.b)).map(n=>({a:b,b:n}))
 }))
 return <><div className="toolbar"><label><input type="checkbox" checked={lastOnly} onChange={e=>setLastOnly(e.target.checked)}/> Mostrar últimas quatro fases</label></div><div className="event-bracket-scroll"><div className="event-bracket-canvas" style={{width:Math.max(1,columns.length)*width,height:canvasHeight}}>
 <svg aria-hidden="true" className="event-bracket-lines" width={Math.max(1,columns.length)*width} height={canvasHeight}>{connections.map(({a,b},i)=><path key={i} d={'M '+(a.x+238)+' '+(a.y+66)+' H '+(a.x+253)+' V '+(b.y+66)+' H '+b.x} fill="none" stroke="currentColor" strokeWidth="1.3" opacity=".6"/>)}</svg>
 {stages.map((rd,i)=><h3 className="event-bracket-label" key={String(rd)} style={{left:12+i*width,width:238}}>{rd==null?'Fase não identificada':'Rodada '+rd}</h3>)}
 {boxes.flat().map(({m,x,y})=><div className="event-bracket-node" key={key(m)} style={{left:x,top:y,width:238}}><MatchCard m={m} onClick={()=>onMatch(m)}/></div>)}
 </div></div></>
}
export default function Events({kind,onCollection}:{kind:EventKind,onCollection:(id:number)=>void}){
 const [collections,setCollections]=useState<EventCollection[]>([])
 const [loaded,setLoaded]=useState(false)
 const [catalog,setCatalog]=useState<Edition[]>([]),[section,setSection]=useState(''),[query,setQuery]=useState(''),[selected,setSelected]=useState(()=>new URLSearchParams(location.search).get('edition')||''),[d,setD]=useState<Detail>(),[error,setError]=useState(''),[catalogError,setCatalogError]=useState(false),[busy,setBusy]=useState(false),[tab,setTab]=useState(()=>['games','rounds','player'].find(t=>new URLSearchParams(location.search).get('tab')===t)||'overview'),[team,setTeam]=useState(''),[player,setPlayer]=useState<Player>(),[match,setMatch]=useState<Match>(),[round,setRound]=useState(()=>new URLSearchParams(location.search).get('round')||''),[k,setK]=useState(10),[search,setSearch]=useState(''),[country,setCountry]=useState(''),[playerQuery,setPlayerQuery]=useState('')
 useEffect(()=>{let live=true;let running=false;let timer:ReturnType<typeof setTimeout>|undefined;
 async function check(){if(!live||running)return;running=true;try{const [editions,legacy]=await Promise.all([
   api<Edition[]>('/events'),
   api<{corpora:EventCollection[]}>('/historical/catalog').then(x=>x.corpora).catch(()=>[]),
 ]);if(live){setCatalog(editions);setCollections(legacy);setLoaded(true);setCatalogError(false)}}catch{if(live){setLoaded(true);setCatalogError(true)}}finally{running=false;if(live)timer=setTimeout(check,5000)}}void check();return()=>{live=false;if(timer)clearTimeout(timer)}},[kind])
 const [params]=useState(()=>new URLSearchParams(location.search))
 const [phase,setPhase]=useState(params.get('phase')||'')
 const [pair,setPair]=useState<string[]>(()=>params.get('first')&&params.get('second')?[params.get('first')!,params.get('second')!]:[])
 const [participant,setParticipant]=useState(params.get('participant')||'')
 const selectedEntry=catalog.find(e=>e.kind===kind&&e.key===selected)
 const available=!!selectedEntry?.available
 useEffect(()=>{if(!selected||!available){setD(undefined);setBusy(false);return}let live=true;setD(undefined);setError('');setBusy(true);api<Detail>('/events/'+selected+(phase?'?phase='+encodeURIComponent(phase):'')).then(x=>{if(live){setD(x);if(participant)setPlayer(x.players.find(p=>p.id===participant))}}).catch(()=>{if(live)setError('Não foi possível abrir esta edição.')}).finally(()=>{if(live)setBusy(false)});return()=>{live=false}},[selected,available,selectedEntry?.imported,selectedEntry?.preparing_count,phase])
 function changePhase(value:string){
   setPhase(value);setPair([]);setRound('');setTab('overview');setMatch(undefined);setPlayer(undefined);setParticipant('')
 }
 const returnParams=new URLSearchParams(location.search)
 if(d?.phase){
   for(const [name,value] of Object.entries({phase:d.phase,tab,round,first:pair[0],second:pair[1],participant:player?.id})){
     if(value)returnParams.set(name,value)
     else returnParams.delete(name)
   }
 }
 const returnSearch=returnParams.toString()
 useEffect(()=>{if(d?.phase)history.replaceState(history.state,'','?'+returnSearch)},[returnSearch,d])

 function choose(e:Edition){if(!e.available)return;changePhase('');setEdition(e.key);setSelected(e.key);setTab('overview');setTeam('');setPlayer(undefined);setMatch(undefined);setRound('');setSearch('');setCountry('');setPlayerQuery('')}
 const editions=catalog.filter(e=>e.kind===kind&&(!section||e.section===section)&&nameMatches(e.label,query))
 const countryEnabled=d?.event.kind==='cup'||d?.event.kind==='olympiad'
 const countryOptions=useMemo(()=>Array.from(new Set(d?.players.map(playerCountry)||[])).sort((a,b)=>a==='__unknown'?1:b==='__unknown'?-1:countryLabel(a).localeCompare(countryLabel(b),'pt-BR')),[d])
 const filteredPlayers=useMemo(()=>d?.players.filter(p=>(!country||playerCountry(p)===country)&&nameMatches(p.name,playerQuery))||[],[d,country,playerQuery])
 const countryGames=useMemo(()=>{
   if(!d||(!country&&!playerQuery.trim()))return null
   const selectedPlayers=new Set(filteredPlayers.map(p=>(p.team||'')+'|'+p.id))
   return new Set(d.games.filter(g=>(['white','black'] as const).some(color=>selectedPlayers.has((d.event.format==='team'?(g[color+'_team' as 'white_team'|'black_team']||''):'')+'|'+playerId(g,color)))).map(g=>g.id))
 },[d,country,playerQuery,filteredPlayers])
 const games=useMemo(()=>{if(!d)return [];return d.games.filter(g=>pair.every(id=>playerId(g,'white')===id||playerId(g,'black')===id)&&(!round||g.round_label.split(/[.-]/)[0]===round)&&(!team||g.white_team===team||g.black_team===team)&&(!player||((playerId(g,'white')===player.id&&(!player.team||g.white_team===player.team))||(playerId(g,'black')===player.id&&(!player.team||g.black_team===player.team))))&&(!match||match.game_ids.includes(g.id))&&(!countryGames||!!match||!!player||!!team||countryGames.has(g.id)))},[d,round,team,player,match,countryGames,pair])
 const rounds=useMemo(()=>Array.from(new Set(d?.games.map(g=>g.round_label.split(/[.-]/)[0])||[])).sort((a,b)=>Number(a)-Number(b)),[d])
 const matches=useMemo(()=>d?.matches.filter(m=>(!team||m.a===team||m.b===team)&&(!round||String(m.round)===round)&&(!countryGames||!!team||m.game_ids.some(id=>countryGames.has(id))))||[],[d,team,round,countryGames])
 const cupMatches=useMemo(()=>d?.matches.filter(m=>!countryGames||m.game_ids.some(id=>countryGames.has(id)))||[],[d,countryGames])
 const t=d?.teams.find(x=>x.name===team)
 const showMatch=(m:Match)=>{setMatch(m);setPlayer(undefined);setRound('');setTab('games')}
 const showPlayer=(p:Player)=>{setPlayer(p);setMatch(undefined);setRound('');setTab('player')}
 const selectTeam=(name:string)=>{setTeam(name);setPlayer(undefined);setMatch(undefined);setRound('');setTab('team')}
 const back=()=>{changePhase('');setEdition('');setSelected('');setD(undefined);setTeam('');setPlayer(undefined);setMatch(undefined);setCountry('');setPlayerQuery('');setError('')}
 return <div>
 {catalogError&&<p role="alert">Não foi possível carregar as edições.</p>}
 {error&&<p role="alert">{error}</p>}
 {!selected||loaded&&!selectedEntry?<section aria-label={eventTitles[kind]}>
  <h2>{eventTitles[kind]}</h2>
  <div className="toolbar">
   <label>Buscar edição<input value={query} onChange={e=>setQuery(e.target.value)} placeholder="Ano ou evento"/></label>
   {catalog.some(e=>e.kind===kind&&e.section==='women')&&<label>Seção<select value={section} onChange={e=>setSection(e.target.value)}><option value="">Todas</option><option value="open">Aberta</option><option value="women">Feminina</option></select></label>}
  </div>
  {!loaded&&<p role="status">Carregando edições…</p>}
  {loaded&&!catalogError&&!editions.length&&<p>Nenhuma edição encontrada.</p>}
  <div className="event-editions">
   {editions.map(e=>{
    const collection=e.available?undefined:collections.find(c=>c.kind===(kind==='world'?'championships':'competition')&&c.edition===e.key&&c.imported>0)
    const available=e.available||Boolean(collection)
    const count=collection?.imported??e.imported??0
    return <button key={e.key} className="panel event-edition" disabled={!available}
     onClick={()=>collection?onCollection(collection.id):choose(e)}>
     <strong>{e.label}</strong>
     <small>{available?count.toLocaleString('pt-BR')+(count===1?' partida':' partidas'):'Edição indisponível'}</small>
     {available&&<span>{collection?'Ver partidas ›':'Ver edição ›'}</span>}
    </button>
   })}
  </div>
 </section>:<>
  <div className="toolbar"><button onClick={back}>← Todas as edições</button></div>
  {(!loaded||busy)&&!d&&<p role="status">Carregando edição…</p>}
  {loaded&&selectedEntry&&!available&&<p>Edição indisponível.</p>}
  {d&&<>
   <header className="panel event-header">
    <div><small>{d.event.section==='women'?'Seção feminina':'Seção aberta'} · {d.event.year}</small>
     <h2>{d.event.label}</h2>
     <p>{d.games.length} {d.games.length===1?'partida':'partidas'}{d.phase!=='pending'&&d.phase!=='inventory'&&<> · {d.players.length} jogadores</>}{d.event.format==='team'?' · '+d.teams.length+' equipes':''}</p>
    </div>
    <div><a href={d.event.url} target="_blank" rel="noreferrer">Fonte das partidas</a>{d.event.results_url&&<p><a href={d.event.results_url} target="_blank" rel="noreferrer">Resultados oficiais</a></p>}</div>
   </header>
   {d.phases&&<div className="toolbar">
     <label>Fase<select aria-label="Fase" value={d.phase} onChange={e=>changePhase(e.target.value)}>
       <option value="inventory">Inventário da edição</option>
       {d.phases.map(p=><option key={p.id} value={p.id}>{p.label} · {p.games} {p.games===1?'partida':'partidas'}</option>)}
     </select></label>
     <span>Inventário da edição · {d.phases.reduce((total,p)=>total+p.games,0)} partidas</span>
     {d.phases.some(p=>p.id==='pending')&&<p role="status">Há partidas com fase pendente, excluídas da classificação.</p>}
   </div>}
   {d.phase==='pending'||d.phase==='inventory'?<GameList games={d.games} search={returnSearch}/>:<>
   {d.publication?.coverage==='partial'&&<p className="event-note">Algumas partidas desta edição estão indisponíveis. Os resultados exibidos podem estar incompletos.</p>}
   <div className="toolbar event-tabs">{[['overview',d.event.format==='team'?'Equipes':d.event.format==='knockout'?'Chaveamento':d.event.format==='match'?'Placar':'Classificação'],['rounds','Rodadas'],['players','Jogadores'],['games','Partidas'],...(team?[['team',team]]:[]),...(player?[['player',player.name]]:[])].map(([id,label])=><button key={id} aria-pressed={tab===id} onClick={()=>{setPair([]);setTab(id);if(id==='overview'||id==='players'||id==='rounds'){setTeam('');setPlayer(undefined);setMatch(undefined);setRound('')}if(id==='games'){setMatch(undefined);setPlayer(undefined);setRound('')}}}>{label}</button>)}</div>
 {countryEnabled&&(tab==='players'||tab==='rounds'||tab==='games'&&!match&&!team||tab==='overview'&&(d.event.kind==='cup'||d.event.kind==='olympiad'))&&<div className="toolbar event-country-filter"><label>País / federação<select value={country} onChange={e=>{setCountry(e.target.value);setMatch(undefined);setPlayer(undefined)}}><option value="">Todos os países</option>{countryOptions.map(x=><option key={x} value={x}>{countryLabel(x)}</option>)}</select></label><label>Buscar jogador<input value={playerQuery} onChange={e=>{setPlayerQuery(e.target.value);setMatch(undefined);setPlayer(undefined)}} placeholder="Nome ou sobrenome"/></label><span role="status">{filteredPlayers.length} de {d.players.length} jogadores</span>{d.players.some(p=>!p.country)&&<small>{d.players.filter(p=>!p.country).length} sem federação identificada</small>}{(country||playerQuery)&&<button onClick={()=>{setCountry('');setPlayerQuery('')}}>Limpar filtros</button>}</div>}
 {tab==='overview'&&d.event.format==='team'&&<><label>Buscar equipe<input value={search} onChange={e=>setSearch(e.target.value)}/></label><div className="event-table-wrap"><table className="event-table"><thead><tr><th>Pos.</th><th>Equipe</th><th>Pts match*</th><th>Pts tabuleiro</th><th>Matches no acervo</th><th>V</th><th>E</th><th>D</th><th>Performance</th></tr></thead><tbody>{d.teams.filter(x=>nameMatches(x.name,search)&&((!country&&!playerQuery.trim())||filteredPlayers.some(p=>p.team===x.name))).map(x=><tr key={x.name}><td>{x.official?.rank??"—"}</td><td><button className="event-name" onClick={()=>selectTeam(x.name)}>{x.name}</button>{x.official&&<small>{x.official.federation}</small>}</td><td><strong>{num(x.official?.match_points??x.match_points)}</strong></td><td>{num(x.official?.board_points??x.points)}</td><td>{x.complete_matches}/{x.official?.matches??x.matches}</td><td>{x.official?.wins??x.match_wins}</td><td>{x.official?.draws??x.match_draws}</td><td>{x.official?.losses??x.match_losses}</td><td>{num(x.performance)}</td></tr>)}</tbody></table></div><small>* Valores oficiais quando disponíveis; caso contrário, 2/1/0 por confronto completo registrado.</small></>}
 {tab==='overview'&&d.event.format==='knockout'&&<>{cupMatches.length?<CupBracket key={country+'|'+playerQuery} matches={cupMatches} onMatch={showMatch} filtered={!!country||!!playerQuery.trim()}/>:<p>Nenhum confronto para a federação selecionada.</p>}</>}
 {tab==='overview'&&d.event.format==='match'&&<div className="event-matches">{d.matches.map(m=><MatchCard key={key(m)} m={m} onClick={()=>showMatch(m)}/>)}</div>}
 {(tab==='players'||tab==='overview'&&d.event.format==='league')&&<><label>Fator K ilustrativo<select value={k} onChange={e=>setK(+e.target.value)}>{[10,20,40].map(v=><option key={v}>{v}</option>)}</select></label><PlayerTable players={countryEnabled?filteredPlayers:d.players} onPlayer={showPlayer} k={k}/>{tab==='overview'&&d.players.length<=20&&<div className="event-table-wrap"><h3>Tabela cruzada</h3><table className="event-table event-cross"><thead><tr><th>Jogador</th>{d.players.map((p,i)=><th key={p.id} title={p.name}>{i+1}</th>)}</tr></thead><tbody>{d.players.map((p,i)=><tr key={p.id}><th>{i+1}. {p.name}</th>{d.players.map(q=><td key={q.id}><CrossCell detail={d} p={p} q={q} open={()=>{setPair([p.id,q.id]);setRound('');setTab('games')}}/></td>)}</tr>)}</tbody></table></div>}</>}
 {tab==='team'&&t&&<>{t.official&&<div className="panel"><strong>Classificação oficial: {t.official.rank}º · {t.official.match_points} pontos de match · {t.official.board_points} pontos de tabuleiro</strong><p>Desempate: {num(t.official.tie_break)} · {t.official.matches} confrontos.</p></div>}<StatCards s={t}/><h3>Confrontos · {t.match_points} pontos de match observados</h3><div className="event-matches">{matches.map(m=><MatchCard key={key(m)} m={m} team onClick={()=>showMatch(m)}/>)}</div><h3>Jogadores da equipe</h3><PlayerTable players={d.players.filter(p=>p.team===team)} k={k} onPlayer={showPlayer}/></>}
 {tab==='player'&&player&&<><h3>{player.name}{player.team?' · '+player.team:''}</h3><p>Federação na edição: {countryLabel(playerCountry(player))}</p><StatCards s={player}/><p>Rating médio: {num(player.average_rating)} · Variação estimada (K={k}): {num(player.rating_delta_k1==null?null:player.rating_delta_k1*k)} · {player.rated_games} partidas com ambos os ratings.</p><GameList games={games} search={returnSearch}/></>}
 {(tab==='rounds'||tab==='games')&&<><div className="toolbar"><label>Rodada<select value={round} onChange={e=>{setRound(e.target.value);setMatch(undefined)}}><option value="">Todas</option>{rounds.map(r=><option key={r}>{r}</option>)}</select></label>{pair.length===2&&<strong>Confronto direto · {pair.map(id=>d.players.find(p=>p.id===id)?.name).join(' × ')}</strong>}{(team||match||pair.length>0)&&<button onClick={()=>{setPair([]);setTeam('');setMatch(undefined);setPlayer(undefined)}}>Limpar filtros</button>}</div>{tab==='rounds'&&matches.length>0?<div className="event-matches">{matches.map(m=><MatchCard key={key(m)} m={m} team={d.event.format==='team'} onClick={()=>showMatch(m)}/>)}</div>:<>{match&&<h3>{match.a} {num(match.score_a)} × {num(match.score_b)} {match.b} · Rodada {match.round??'—'}</h3>}<GameList games={games} search={returnSearch}/></>}</>}
 </>}</>}</>}</div>
}
