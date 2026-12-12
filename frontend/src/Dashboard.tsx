import {useEffect,useMemo,useState} from 'react'
import {api} from './api'
import {watchStatsRevision} from './statsRevision'
import TimeManagement from './TimeManagement'
import TrainingPerformance from './TrainingPerformance'
import {speedLabel} from './studyThemes'

type Group={name:string,games:number,wins:number,losses:number,draws:number,game_id:number}
type Point={date:string,rating:number,game_id:number}
type Rating={source:string,speed:string,account_id:number|null,points:Point[],peak:Point|null,delta:number|null,drawdown:{points:number}|null,plateau:{start:string,end:string,games:number}|null}
type Stats={revision:number,total:number,personal_games:number,completed_personal_games:number,outcomes:{win:number,loss:number,draw:number},ratings:Rating[],gaps:{days:number,from:string,to:string,game_id:number}[],streaks:{win:number,loss:number},colors:Group[],openings:Group[],opponents:Group[],opponent_bands:Group[],hours_utc:Group[],months:Group[],terminations:Group[],accuracy:{all:number|null,white:number|null,black:number|null},analysed_plies:number,best_game:{game_id:number,accuracy:number,opponent:string}|null,worst_move:{game_id:number,ply:number,san:string,loss:number}|null,best_win:{game_id:number,opponent:string,rating:number}|null,mates:{received:number,delivered:number},piece_moves:Record<string,number>,piece_captures:Record<string,number>,clock:{mean_remaining_seconds:number|null,observations:number,critical_errors_under_30s:number,analysed_under_30s:number},conversion:{wins:number,opportunities:number},recovery:{non_losses:number,opportunities:number},previous?:{start:string,end:string,total:number,accuracy:{all:number|null}}}
type Account={id:number,source:string,username:string}
const f=(n:number|null,unit='')=>n==null?'—':n.toLocaleString('pt-BR',{maximumFractionDigits:1})+unit;
const href=(id:number,ply?:number)=>'?game='+id+(ply?'&ply='+ply:'');

function exportSummary(s:Stats){const esc=(v:unknown)=>String(v).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;');const rows=[['Partidas',s.total],['Vitórias',s.outcomes.win],['Derrotas',s.outcomes.loss],['Empates',s.outcomes.draw],['Precisão',f(s.accuracy.all,'%')],['Maior sequência de vitórias',s.streaks.win]];const svg='<svg xmlns="http://www.w3.org/2000/svg" width="800" height="510" viewBox="0 0 800 510"><rect width="800" height="510" fill="#17231e"/><g fill="#e9eee9" font-family="sans-serif"><text x="42" y="62" font-size="34" font-weight="bold">Chess Builder</text>'+rows.map(([k,v],i)=>'<text x="42" y="'+(130+i*58)+'" font-size="22">'+esc(k)+'</text><text x="755" y="'+(130+i*58)+'" text-anchor="end" font-size="28" fill="#b7de9c">'+esc(v)+'</text>').join('')+'</g></svg>';const url=URL.createObjectURL(new Blob([svg],{type:'image/svg+xml'}));const a=document.createElement('a');a.href=url;a.download='chess-builder-retrospectiva.svg';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000)}
const snapshots=new Map<string,Stats>()

const platforms:Record<string,string>={'chess.com':'Chess.com',lichess:'Lichess',pgn:'PGN',bot:'Adversários',otb:'Presencial'}
const dateLabel=(date:string)=>date.slice(0,10).split('-').reverse().join('/')
const percent=(n:number,total:number)=>total?f(100*n/total,'%'):'—'
const ratingKey=(r:Rating)=>[r.source,r.account_id,r.speed].join('/')
const cardNames={rating:'Classificação',activity:'Partidas do perfil',results:'Vitórias',quality:'Precisão'}
type Card=keyof typeof cardNames
const icons={
 rating:'M3 18 10 11 14 15 21 6 M15 6H21V12',
 activity:'M4 20V10H8V20Z M10 20V4H14V20Z M16 20V13H20V20Z',
 results:'M7 4H17V9C17 18 7 18 7 9Z M7 6H3Q3 12 8 12 M17 6H21Q21 12 16 12 M12 16V20 M8 20H16',
 quality:'M21 12A9 9 0 1 1 12 3 M17 12A5 5 0 1 1 12 7 M12 12L21 3 M17 3V7H21',
 filter:'M3 7H7 M11 7H21 M3 17H13 M17 17H21 M7 5H11V9H7Z M13 15H17V19H13Z',
 download:'M12 3V15 M7 10L12 15 17 10 M4 15V20H20V15',
 play:'M6 4L19 12 6 20Z',
}
function Icon({name}:{name:keyof typeof icons}){
 return <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true"><path d={icons[name]}/></svg>
}

function RatingPlot({rating:r}:{rating:Rating}){
 const [selected,select]=useState<number>()
 const p=r.points,last=p.length-1
 const index=Math.min(selected??last,last)
 const point=p[index]
 const {high,step,top,span,x,y,line}=useMemo(()=>{
  const low=p.reduce((min,x)=>Math.min(min,x.rating),Infinity)
  const high=p.reduce((max,x)=>Math.max(max,x.rating),-Infinity)
  const step=Math.max(5,Math.ceil((high-low+10)/20)*5)
  const top=Math.ceil((high+low)/10)*5+2*step
  const start=Date.parse(p[0].date),span=Date.parse(p[last].date)-start
  const x=(i:number)=>span>0?(Date.parse(p[i].date)-start)/span:last?i/last:0.5
  const y=(n:number)=>(top-n)/(4*step)
  const line=p.map((v,i)=>x(i)*1000+','+y(v.rating)*200).join(' ')
  return {high,step,top,span,x,y,line}
 },[p,last])
 function inspect(e:React.PointerEvent<HTMLDivElement>){
  const rect=e.currentTarget.getBoundingClientRect()
  const pos=(e.clientX-rect.left)/rect.width
  let left=0,right=last
  while(left<right){
   const middle=Math.floor((left+right)/2)
   if(x(middle)<pos)left=middle+1
   else right=middle
  }
  select(left&&pos-x(left-1)<x(left)-pos?left-1:left)
 }
 return <>
  <div className="rating-facts">
   <span>Pico <b>{high}</b></span>
   <span>Variação <b>{(r.delta??0)>0?'+':''}{r.delta??'—'}</b></span>
   <span>Queda máxima <b>{r.drawdown?.points??'—'}</b></span>
  </div>
  <div className="rating-plot" onPointerMove={e=>{if(e.pointerType==='mouse'||e.buttons)inspect(e)}} onPointerDown={inspect}
   role="slider" aria-label="Histórico de rating" tabIndex={0} aria-valuemin={1} aria-valuemax={p.length}
   aria-valuenow={index+1} aria-valuetext={dateLabel(point.date)+', '+point.rating+' pontos'}
   onKeyDown={e=>{
    const next=({ArrowLeft:index-1,ArrowDown:index-1,ArrowRight:index+1,ArrowUp:index+1,Home:0,End:last})[e.key]
    if(next!=null){e.preventDefault();select(Math.max(0,Math.min(last,next)))}
   }}>
   {[0,1,2,3,4].map(i=><div className="rating-guide" key={i} style={{top:i*25+'%'}}><span>{top-i*step}</span></div>)}
   <svg viewBox="0 0 1000 200" preserveAspectRatio="none" aria-hidden="true">
    <defs><linearGradient id="rating-wash" x1="0" y1="0" x2="0" y2="1">
     <stop stopColor="currentColor" stopOpacity=".34"/><stop offset="1" stopColor="currentColor" stopOpacity=".02"/>
    </linearGradient></defs>
    {last>0&&<><polygon points={'0,200 '+line+' 1000,200'} fill="url(#rating-wash)"/>
     <polyline points={line} stroke="currentColor" strokeLinejoin="round" strokeWidth="2.5" fill="none" vectorEffect="non-scaling-stroke"/></>}
   </svg>
   <div className="rating-cursor" style={{left:x(index)*100+'%'}}><i style={{top:y(point.rating)*100+'%'}}/></div>
  </div>
  <div className="rating-dates"><span>{dateLabel(p[0].date)}</span>{span>0&&<span>{dateLabel(p[last].date)}</span>}</div>
  <div className="rating-detail">
   <span>{dateLabel(point.date)} · <b>{point.rating} pontos</b></span>
   <a href={href(point.game_id)}>{index===last?'Última partida':'Abrir partida'} →</a>
  </div>
  {r.plateau&&<small>Variação de até 50 pontos em {r.plateau.games} partidas, de {dateLabel(r.plateau.start)} a {dateLabel(r.plateau.end)}.</small>}
 </>
}

const outcomes=['Vitórias','Empates','Derrotas']
function Results({s}:{s:Stats}){
 const {win,draw,loss}=s.outcomes
 const total=win+draw+loss
 const angle=(n:number)=>360*n/total+'deg'
 const background=total?'conic-gradient(var(--win) '+angle(win)+', var(--draw) 0 '+angle(win+draw)+', var(--loss) 0)':'var(--line)'
 return <section className="panel result-card">
  <h2>Resultados</h2>
  <div className="result-ring" style={{background}}><div><strong>{f(total)}</strong><small>{total===1?'concluída':'concluídas'}</small></div></div>
  {[win,draw,loss].map((v,i)=><div key={i} className="result-line">
   <span><i className={'outcome-'+i}/>{outcomes[i]}</span><b>{f(v)}</b><span>{percent(v,total)}</span>
  </div>)}
  <a href="?page=library">Ver partidas →</a>
 </section>
}

function Groups({rows,activity=false}:{rows:Group[],activity?:boolean}){
 const [limit,setLimit]=useState(8)
 const max=rows.reduce((max,g)=>Math.max(max,g.games),1)
 if(!rows.length)return <p>Não há partidas com essas informações nos filtros escolhidos.</p>
 return <>
  <p className="group-caption">{activity?'Total de partidas':'Vitórias / Empates / Derrotas'} · Selecione uma linha para rever a partida mais recente.</p>
  {rows.slice(0,limit).map(row=>{
   const values=[row.wins,row.draws,row.losses]
   const name=({white:'Brancas',black:'Pretas'}[row.name]??row.name)
   return <a className="breakdown" key={row.name} href={href(row.game_id)}>
    <span>{name}</span>
    <span className="breakdown-bar" aria-hidden="true">{activity?<i style={{width:100*row.games/max+'%'}}/>:
     values.map((v,i)=><i key={i} className={'outcome-'+i} style={{width:100*v/row.games+'%'}}/>)}</span>
    <b>{activity?f(row.games):values.map(v=>f(v)).join(' / ')}</b>
   </a>
  })}
  {rows.length>8&&<div className="dash-tools">
   {limit<rows.length&&<button onClick={()=>setLimit(limit+16)}>Ver mais ({rows.length-limit})</button>}
   {limit>8&&<button onClick={()=>setLimit(8)}>Mostrar menos</button>}
  </div>}
 </>
}

const groups={openings:'Aberturas',colors:'Cor das peças',opponents:'Adversários',opponent_bands:'Rating dos adversários',terminations:'Encerramentos'}
const pieces:Record<string,string>={P:'Peão',N:'Cavalo',B:'Bispo',R:'Torre',Q:'Dama',K:'Rei'}
function Quality({s}:{s:Stats}){
 const metrics=[
  ['Precisão de brancas',s.accuracy.white],['Precisão de pretas',s.accuracy.black],
  ['Conversão de vantagem',s.conversion.opportunities?100*s.conversion.wins/s.conversion.opportunities:null],
  ['Recuperação em desvantagem',s.recovery.opportunities?100*s.recovery.non_losses/s.recovery.opportunities:null]
 ] as const
 return <>
  <h2>Qualidade dos lances</h2>
  {s.analysed_plies?<p>{f(s.analysed_plies)} lances analisados</p>:<p><a href="?page=analysis">Analise suas partidas</a> para acompanhar a precisão.</p>}
  {metrics.map(([name,v])=><div className="quality-row" key={name}>
   <span>{name}</span><b>{f(v,'%')}</b><div className="breakdown-bar">{v!=null&&<i style={{width:v+'%'}}/>}</div>
  </div>)}
  <small>A conversão mede quantas vantagens viraram vitórias. A recuperação mostra quantas vezes você evitou uma derrota após ficar em desvantagem.</small>
  {!!Object.keys(s.piece_moves).length&&<details><summary>Atividade das peças</summary>
   <table><thead><tr><th>Peça</th><th>Lances</th><th>Capturas</th></tr></thead><tbody>
    {Object.entries(s.piece_moves).map(([key,v])=><tr key={key}><td>{pieces[key]}</td><td>{f(v)}</td><td>{f(s.piece_captures[key]||0)}</td></tr>)}
   </tbody></table>
  </details>}
 </>
}

function Records({s}:{s:Stats}){
 return <section className="panel records">
  <h2>Destaques</h2>
  <div><span>Vitórias consecutivas</span><b>{f(s.streaks.win)}</b></div>
  <div><span>Derrotas consecutivas</span><b>{f(s.streaks.loss)}</b></div>
  <div><span>Xeque-mates aplicados</span><b>{f(s.mates.delivered)}</b></div>
  <div><span>Xeque-mates recebidos</span><b>{f(s.mates.received)}</b></div>
  {s.best_win&&<a href={href(s.best_win.game_id)}>Melhor vitória · {s.best_win.opponent} ({s.best_win.rating}) →</a>}
  {s.best_game&&<a href={href(s.best_game.game_id)}>Melhor partida · {f(s.best_game.accuracy,'%')} contra {s.best_game.opponent} →</a>}
  {s.worst_move&&<a href={href(s.worst_move.game_id,s.worst_move.ply)}>Lance mais custoso · {s.worst_move.san} (−{f(s.worst_move.loss,' p.p.')}) →</a>}
 </section>
}

function period(days:number){
 const date=new Date()
 const end=date.toISOString().slice(0,10)
 date.setUTCDate(date.getUTCDate()-days+1)
 return {start:date.toISOString().slice(0,10),end}
}
const filterKeys=['start','end','account_id','source','speed']
const compact=(values:Record<string,string>)=>Object.fromEntries(Object.entries(values).filter(([,v])=>v))

export default function Dashboard(){
 const params=new URLSearchParams(location.search)
 if(params.get('view')==='training'){
  params.delete('view')
  return <section className="dashboard">
   <div className="dash-heading"><h1>Desempenho de treino</h1></div>
   <div className="dash-pages">
    <a href={'?'+params}>← Minhas partidas</a>
    <span aria-current="page">Desempenho de treino</span>
   </div>
   <TrainingPerformance/>
  </section>
 }
 return <Overview initial={params}/>
}

function Overview({initial}:{initial:URLSearchParams}){
 const [query,setQuery]=useState<Record<string,string>>(()=>Object.fromEntries([...initial].filter(([key])=>filterKeys.includes(key))))
 const [s,setS]=useState<Stats>()
 const [refresh,setRefresh]=useState(0)
 const [accounts,setAccounts]=useState<Account[]>([])
 const [accountsFailed,setAccountsFailed]=useState(false)
 const [error,setError]=useState('')
 const [story,setStory]=useState<number|null>(null)
 const [card,setCard]=useState<Card>(()=>{
  const value=initial.get('chart')
  return value&&Object.hasOwn(cardNames,value)?value as Card:'rating'
 })
 const [stream,setStream]=useState(initial.get('stream')||'')
 const [group,setGroup]=useState<keyof typeof groups>(()=>{
  const value=initial.get('group')
  return value&&Object.hasOwn(groups,value)?value as keyof typeof groups:'openings'
 })
 const [hourly,setHourly]=useState(initial.get('activity')==='hours')
 const [filters,setFilters]=useState(false)
 const invalid=!!(query.start&&query.end&&query.end<query.start)
 const selection=compact({...query,chart:card==='rating'?'':card,stream,group:group==='openings'?'':group,activity:hourly?'hours':''})
 const home='?'+new URLSearchParams({page:'dashboard',...selection})
 const training=home+'&view=training'
 const set=(key:string,value:string)=>setQuery(current=>({...current,[key]:value}))

 useEffect(()=>{
  const controller=new AbortController()
  api<Account[]>('/accounts',{signal:controller.signal}).then(data=>{
   if(!controller.signal.aborted){setAccounts(data);setAccountsFailed(false)}
  }).catch(()=>{if(!controller.signal.aborted)setAccountsFailed(true)})
  return ()=>controller.abort()
 },[refresh])
 useEffect(()=>{
  setError('')
  setStory(null)
  if(invalid){setS(undefined);return}
  const key=new URLSearchParams(Object.entries(compact(query)).sort()).toString()
  setS(snapshots.get(key))
  return watchStatsRevision(async(revision,signal)=>{
   const cached=snapshots.get(key)
   if(cached?.revision===revision){setS(cached);return}
   const stats=await api<Stats>('/dashboard?'+key,{signal})
   if(signal.aborted)return
   snapshots.set(key,stats)
   while(snapshots.size>8)snapshots.delete(snapshots.keys().next().value!)
   setS(stats)
  },setError)
 },[query,refresh,invalid])

 const stories=s?[
  {title:'Sua trajetória',value:s.total,desc:'Partidas no período'},
  {title:'Precisão',value:f(s.accuracy.all,'%'),desc:s.analysed_plies+' lances analisados'},
  {title:'Maior sequência',value:s.streaks.win,desc:'Vitórias consecutivas'},
  {title:'Melhor vitória',value:s.best_win?.rating??'—',desc:s.best_win?.opponent||'Sem rating',id:s.best_win?.game_id},
  {title:'Lance mais custoso',value:s.worst_move?.san||'—',desc:f(s.worst_move?.loss??null,' p.p.'),id:s.worst_move?.game_id,ply:s.worst_move?.ply},
  {title:'Melhor partida',value:f(s.best_game?.accuracy??null,'%'),desc:s.best_game?.opponent||'Sem análise completa',id:s.best_game?.game_id},
  {title:'Xeque-mates',value:s.mates.delivered,desc:s.mates.received+' recebidos'}
 ]:[]
 useEffect(()=>{
  if(story===null)return
  function handle(e:KeyboardEvent){
   if(e.key==='Escape')setStory(null)
   else if(e.key==='ArrowRight')setStory(i=>Math.min((i??0)+1,stories.length-1))
   else if(e.key==='ArrowLeft')setStory(i=>Math.max((i??0)-1,0))
  }
  window.addEventListener('keydown',handle)
  return ()=>window.removeEventListener('keydown',handle)
 },[story,stories.length])

 const ratings=s?.ratings.filter(r=>r.points.length)??[]
 const rating=ratings.find(r=>ratingKey(r)===stream)??ratings.reduce<Rating|undefined>((best,r)=>!best||r.points.length>best.points.length?r:best,undefined)
 const streamName=(r:Rating)=>[platforms[r.source]??r.source,speedLabel(r.speed),accounts.find(a=>a.id===r.account_id)?.username].filter(Boolean).join(' · ')
 const cards=s?[
  {key:'rating',value:rating?rating.points.at(-1)!.rating:'—',caption:rating?speedLabel(rating.speed)+' · '+(platforms[rating.source]??rating.source):'Evolução do rating'},
  {key:'activity',value:f(s.personal_games),caption:f(s.total)+' importadas'},
  {key:'results',value:f(s.outcomes.win),caption:s.completed_personal_games?percent(s.outcomes.win,s.completed_personal_games)+' das concluídas':'Por abertura e cor'},
  {key:'quality',value:f(s.accuracy.all,'%'),caption:s.analysed_plies?f(s.analysed_plies)+' lances analisados':'Qualidade dos lances'},
 ] as const:[]
 const customPeriod=(query.start||query.end)&&![7,30,90,365].some(n=>period(n).start===query.start&&period(n).end===query.end)
 const filtered=!!Object.keys(compact(query)).length
 return <section className="dashboard" data-game-origin={home}>
  <div className="dash-heading">
   <h1>Seu xadrez, em perspectiva.</h1>
   <div className="dash-tools">
    <button disabled={!s} onClick={()=>setStory(0)}><Icon name="play"/>Retrospectiva</button>
    <button disabled={!s} title="Exportar imagem" aria-label="Exportar imagem" onClick={()=>s&&exportSummary(s)}><Icon name="download"/></button>
   </div>
  </div>
  <div className="dash-pages">
   <span aria-current="page">Minhas partidas</span>
   <a href={training}>Desempenho de treino →</a>
  </div>
  <div className="dash-controls">
   <div className="period-switch" role="group" aria-label="Período">
    {[7,30,90,365,0].map(days=><button key={days}
     aria-pressed={days?query.start===period(days).start&&query.end===period(days).end:!query.start&&!query.end}
     onClick={()=>setQuery({...query,...(days?period(days):{start:'',end:''})})}>
     {days===365?'1 ano':days?days+' dias':'Tudo'}
    </button>)}
   </div>
   <select aria-label="Ritmo" value={query.speed||''} onChange={e=>set('speed',e.target.value)}>
    <option value="">Todos os ritmos</option>
    {['bullet','blitz','rapid','classical'].map(x=><option value={x} key={x}>{speedLabel(x)}</option>)}
   </select>
   <button aria-expanded={filters} aria-controls="dash-filters" onClick={()=>setFilters(!filters)}><Icon name="filter"/>Filtrar resultados</button>
  </div>
  <div className="dash-extra" id="dash-filters" hidden={!filters}>
   {accountsFailed&&<p role="status">Não foi possível carregar as contas. Atualize as estatísticas para tentar de novo.</p>}
   <label>Conta<select value={query.account_id||''} onChange={e=>set('account_id',e.target.value)}>
    <option value="">Todas as contas</option>
    {accounts.map(a=><option key={a.id} value={a.id}>{platforms[a.source]??a.source} · {a.username}</option>)}
   </select></label>
   <label>Plataforma<select value={query.source||''} onChange={e=>set('source',e.target.value)}>
    <option value="">Todas as plataformas</option>
    {['chess.com','lichess','pgn'].map(key=><option value={key} key={key}>{platforms[key]}</option>)}
   </select></label>
   <label>De<input type="date" value={query.start||''} onChange={e=>set('start',e.target.value)}/></label>
   <label>Até<input type="date" value={query.end||''} onChange={e=>set('end',e.target.value)}/></label>
   <button onClick={()=>setQuery({})}>Limpar</button>
   <button onClick={()=>{snapshots.clear();setRefresh(v=>v+1)}}>Atualizar estatísticas</button>
  </div>
  {!filters&&(customPeriod||query.account_id||query.source)&&<div className="dash-tools">
   {customPeriod&&<span>{query.start&&'De '+dateLabel(query.start)} {query.end&&'até '+dateLabel(query.end)}</span>}
   <span>{platforms[query.source]} {accounts.find(a=>String(a.id)===query.account_id)?.username}</span>
   <button onClick={()=>setQuery({})}>Limpar filtros</button>
  </div>}
  {invalid?<p role="alert">Escolha uma data final igual ou posterior à inicial.</p>:error&&<p role="alert">
   Não foi possível atualizar as estatísticas. <button onClick={()=>setRefresh(x=>x+1)}>Tentar novamente</button>
  </p>}
  {!s?!invalid&&!error&&<p role="status">Carregando estatísticas…</p>:<>
   <div role="group" aria-label="Gráficos de desempenho" className="dash-cards">
    {cards.map(({key,value,caption})=><button className="stat" key={key} aria-pressed={card===key}
     aria-controls="performance-chart" onClick={()=>setCard(key)}>
     <span><Icon name={key}/><span>{cardNames[key]}</span></span><strong>{value}</strong><small>{caption}</small>
    </button>)}
   </div>
   <div className="dash-grid">
    <section id="performance-chart" className="panel dash-chart" aria-label={cardNames[card]}>
     {card==='rating'&&<>
      <div className="chart-heading">
       <h2>Evolução da classificação</h2>
       {rating&&<select aria-label="Histórico por conta e ritmo" value={ratingKey(rating)} onChange={e=>setStream(e.target.value)}>
        {ratings.map(r=><option key={ratingKey(r)} value={ratingKey(r)}>{streamName(r)}</option>)}
       </select>}
      </div>
      {rating?<RatingPlot key={ratingKey(rating)} rating={rating}/>:<div className="dash-empty">
       <span aria-hidden="true">♞</span>
       <h3>{s.total?'Sem classificação neste período':filtered?'Nenhuma partida encontrada':'Comece pelo seu histórico'}</h3>
       <p>{s.total?'O gráfico usa partidas do perfil com data e rating.':filtered?'Experimente ampliar o período ou mudar o ritmo.':'Importe suas partidas do Chess.com ou do Lichess para acompanhar sua evolução.'}</p>
       {filtered?<button onClick={()=>setQuery({})}>Ver todo o histórico</button>:<a href="?page=import">Importar partidas →</a>}
      </div>}
     </>}
     {card==='activity'&&<>
      <div className="chart-heading"><h2>Atividade</h2>
       <select aria-label="Agrupar atividade" value={hourly?'hours':'months'} onChange={e=>setHourly(e.target.value==='hours')}>
        <option value="months">Por mês</option><option value="hours">Por horário (UTC)</option>
       </select>
      </div>
      <Groups key={String(hourly)} activity rows={hourly?[...s.hours_utc].sort((a,b)=>a.name.localeCompare(b.name)):
       [...s.months].sort((a,b)=>b.name.localeCompare(a.name)).map(row=>({...row,name:row.name.split('-').reverse().join('/')}))}/>
      {!!s.gaps.length&&<details><summary>Pausas e retornos</summary>{s.gaps.map(g=><p key={g.game_id}>
       <a href={href(g.game_id)}>Retorno em {dateLabel(g.to)} após {g.days} dias →</a>
      </p>)}</details>}
     </>}
     {card==='results'&&<>
      <div className="chart-heading"><h2>Resultados por grupo</h2>
       <select aria-label="Agrupar resultados" value={group} onChange={e=>setGroup(e.target.value as keyof typeof groups)}>
        {Object.entries(groups).map(([key,name])=><option key={key} value={key}>{name}</option>)}
       </select>
      </div>
      <Groups key={group} rows={s[group]}/>
     </>}
     {card==='quality'&&<Quality s={s}/>}
    </section>
    <Results s={s}/>
   </div>
   <p className="dash-note">Partidas com mais de 10 lances. Os resultados consideram apenas as partidas concluídas do perfil.</p>
   {s.previous&&<p>Período anterior · {dateLabel(s.previous.start)} a {dateLabel(s.previous.end)} · {f(s.previous.total)} partidas · precisão {f(s.previous.accuracy.all,'%')}</p>}
   <div className="dash-grid">
    <TimeManagement query={query} revision={s.revision} clock={s.clock}/>
    <Records s={s}/>
   </div>
  </>}
  {story!==null&&stories[story]&&<div className="story-overlay" role="dialog" aria-label="Retrospectiva">
   <div className="story panel">
    <div className="toolbar"><span>{story+1}/{stories.length}</span><button style={{marginLeft:'auto'}} autoFocus onClick={()=>setStory(null)}>Fechar</button></div>
    <h2>{stories[story].title}</h2><strong>{stories[story].value}</strong><p>{stories[story].desc}</p>
    {stories[story].id&&<a href={href(stories[story].id!,stories[story].ply)}>Ver partida</a>}
    <div className="toolbar"><button disabled={story===0} onClick={()=>setStory(story-1)}>Anterior</button>
     <button disabled={story===stories.length-1} onClick={()=>setStory(story+1)}>Próximo</button></div>
   </div>
  </div>}
 </section>
}
