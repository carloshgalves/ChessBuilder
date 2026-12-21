import {useEffect,useRef,useState,type ComponentProps} from 'react'
import Board,{squares} from './Board'
import Bots from './Bots'
import type {BotGame} from './Bots'
import {api} from './api'
import {ThemeOptions,useThemeCatalog,type ThemeGroups} from './studyThemes'
import './thematic-games.css'

type Mode='opening'|'endgame'|'library'
type Color='white'|'black'
type Position={ply:number,fen:string,next_uci:string|null,next_san:string|null}
type Example=Position&{label:string}
type Game=Position&{
 id:number,white:string,black:string,result:string,played_at:string|null,site?:string|null,year?:string|null,
 playable:boolean,master:number,squares:string[],model_color:Color,theme_color:Color,model_player:string,opening:string|null,eco:string|null,example:Example|null,
 topic?:string,engine_move?:string|null,engine_san?:string
}
type Result={games:Game[],players:string[],total:number,indexing:boolean,pending:number|null}
const scopes={masters:'Grandes mestres e campeões',champions:'Campeões mundiais',master_vs_master:'Grande mestre × grande mestre',
 elite:'Dois GMs com Elo 2700+',personal:'Minhas partidas',all:'Todas as partidas'}
const topics={
 middlegame:[
  ['hanging_pawns','Peões colgantes','Compare o avanço de um dos peões centrais com a manutenção da dupla lado a lado. Qual ruptura abre uma coluna para as suas torres?'],
  ['isolated_queen_pawn','Peão da dama isolado','Procure a ruptura na coluna d e o apoio das peças ao avanço. Observe como o adversário tenta bloquear a casa à frente do peão.'],
  ['bishop_pair','Par de bispos','Escolha uma ruptura que abra diagonais para os bispos. Procure alvos nas duas alas antes de trocar um deles.'],
  ['passed_pawn','Peão passado','Examine as casas de bloqueio e as peças que podem apoiar o avanço do peão.']
 ],
 endgame:[
  ['bishop_knight_vs_knights','Bispo e cavalo contra dois cavalos','Com bispo e cavalo, procure alvos em alas opostas e diagonais abertas. Com os dois cavalos, procure postos avançados onde possam se apoiar.'],
  ['pawns','Finais de peões','Compare a atividade dos reis, a oposição e as casas de entrada. Conte os tempos antes de iniciar uma corrida de peões.'],
  ['minor','Finais de peças menores','Compare as casas de bloqueio e a mobilidade das peças menores. Identifique uma rota para aproximar o rei.'],
  ['rooks','Finais de torres','Procure uma coluna de entrada para a torre. Compare a atividade atrás dos peões passados com a possibilidade de cortar o rei adversário.'],
  ['queens','Finais de damas','Antes de avançar um peão, examine os xeques disponíveis para os dois lados e procure abrigo para o rei.']
 ]
}
const pages={opening:'repertoire',endgame:'endgames',library:'models'}
const endgameMaterial={
 ...Object.fromEntries(topics.endgame.map(([key,label])=>[key,label])),
}
const plans=Object.fromEntries([...topics.middlegame,...topics.endgame].map(([key,,plan])=>[key,plan]))
const phaseOptions:Record<string,string>={any:'Todas as fases',opening:'Abertura',middlegame:'Meio-jogo',endgame:'Finais'}
const counterplans:Record<string,string>={
 hanging_pawns:'Procure pressionar a dupla com as peças. Se um peão avançar, examine a casa que ele deixou e se o outro peão pode ser bloqueado.',
 isolated_queen_pawn:'Tente ocupar a casa à frente do peão isolado e dobrar a pressão sobre a coluna d. Antes de trocar peças, verifique se o peão pode avançar.',
 bishop_pair:'Procure postos avançados protegidos para os cavalos. Observe se é possível fechar o centro ou trocar um dos bispos antes que as diagonais se abram.'
}
const colorName={white:'Brancas',black:'Pretas'}
const pageSize=12

export function ModelExample({example,color,position,displayedMove,arrow}: {example:Example,color:Color,position:Position,displayedMove:string|null|undefined,arrow:boolean}){
 const hideSan=!arrow&&example.ply===position.ply&&!!displayedMove&&example.next_uci===displayedMove
 return <strong>{example.label} · {example.fen.split(' ')[5]}{color==='white'?'.':'…'}{!hideSan&&example.next_san&&' '+example.next_san}</strong>
}

function modelSquares(fen:string,color:Color,topic:string){
 return squares(fen).flatMap((piece,i)=>{
  const square='abcdefgh'[i%8]+(8-Math.floor(i/8))
  const own=piece && (color==='white'?piece===piece.toUpperCase():piece===piece.toLowerCase())
  const kind=piece.toLowerCase()
  const matches=topic==='bishop_knight_vs_knights'?['b','n'].includes(kind):
   own && ((topic==='hanging_pawns'&&kind==='p'&&'cd'.includes(square[0]))||
   (topic==='isolated_queen_pawn'&&kind==='p'&&square[0]==='d')||(topic==='bishop_pair'&&kind==='b'))
  return matches?[square]:[]
 })
}

function ModelFilter({label,selectedLabel,...select}:ComponentProps<'select'>&{label:string,selectedLabel:string}){
 return <label>{label}
  <span className="model-select">
   <span aria-hidden="true">{selectedLabel}</span>
   <select aria-label={label} {...select}/>
  </span>
 </label>
}

export default function ThematicGames({mode}:{mode:Mode}){
 const [initial]=useState(()=>new URLSearchParams(location.search))
 const explorer=mode==='library'
 const {catalog,catalogError}=useThemeCatalog(mode!=='opening')
 const [ofPhase,setOfPhase]=useState(()=>{
  const value=initial.get('phase')??'any'
  return Object.hasOwn(phaseOptions,value)?value:'any'
 }),[opening,setOpening]=useState(initial.get('opening')||'')
 const [queueMessage,setQueueMessage]=useState(''),[queueing,setQueueing]=useState(false)
 const groups:ThemeGroups=mode==='endgame'?{
  material:{...endgameMaterial,...catalog?.groups.material,pure_rooks:'Apenas torres e peões',pure_queens:'Apenas damas e peões'},
  endgame_technique:catalog?.groups.endgame_technique??{},
 }:(catalog?.groups??{})
 const labels=Object.assign({},...Object.values(groups)) as Record<string,string>
 const defaultTopic=explorer?'mix':mode==='opening'?'line':'bishop_knight_vs_knights'
 const [topic,setTopic]=useState(initial.get('topic')??defaultTopic)
 const currentTopic=Object.hasOwn(labels,topic)?topic:defaultTopic
 const previousStudy=mode==='endgame'&&currentTopic!==topic&&Object.values(catalog?.groups??{}).some(group=>Object.hasOwn(group,topic))
 const allowedScopes=Object.entries(scopes).filter(([key])=>explorer||key==='masters'||key==='all')
 const [scope,setScope]=useState(()=>{
  const value=initial.get('scope')??'masters'
  return allowedScopes.some(([key])=>key===value)?value:'masters'
 })
 const [color,setColor]=useState(['white','black'].includes(initial.get('color')||'')?initial.get('color')!:''),[player,setPlayer]=useState(initial.get('player')||'')
 const path=mode==='opening'?initial.get('path')||'':''
 const line=initial.get('line')||'Linha selecionada'
 const [offset,setOffset]=useState(()=>{const n=Number(initial.get('offset'));return Number.isSafeInteger(n)&&n>0?n:0})
 const [selected,setSelected]=useState(Number(initial.get('selected'))||0)
 const [showExample,setShowExample]=useState(initial.get('moment')==='example')
 const [arrow,setArrow]=useState(()=>localStorage.getItem('cb.models.arrow')==='1')
 const [data,setData]=useState<Result>(),[error,setError]=useState(''),[retry,setRetry]=useState(0)
 const [starting,setStarting]=useState(false),[practice,setPractice]=useState<{bot:BotGame,game:Game,plan:string}>(),[practiceError,setPracticeError]=useState('')
 const lock=useRef(false)
 const game=data?.games.find(g=>g.id===selected)||data?.games[0]
 const displayedTopic=explorer&&currentTopic==='mix'&&game?.topic?game.topic:currentTopic
 const title=mode==='opening'?line:labels[displayedTopic]??'Tema'
 const typicalPlan=mode==='opening'?'Navegue pelos lances seguintes para estudar a continuação.':
  plans[displayedTopic]??(game?.engine_move
   ?'A seta indica a continuação analisada pelo Stockfish. Abra a partida para comparar com o lance jogado.'
   :'Examine a posição e compare com a continuação da partida.')
 const position=showExample&&game?.example?game.example:game
 const plan=game&&game.theme_color!==game.model_color?(counterplans[displayedTopic]||typicalPlan):typicalPlan
 const params=new URLSearchParams({page:pages[mode],topic:currentTopic})
 if(!explorer)params.set('view','models')
 if(scope!=='masters')params.set('scope',scope)
 if(explorer&&ofPhase!=='any')params.set('phase',ofPhase)
 if(explorer&&opening)params.set('opening',opening)
 if(color)params.set('color',color)
 if(player)params.set('player',player)
 if(offset)params.set('offset',String(offset))
 if(path){
  params.set('path',path);params.set('line',line)
  for(const key of ['family','variant']){const value=initial.get(key);if(value)params.set(key,value)}
 }
 if(showExample)params.set('moment','example')
 if(selected)params.set('selected',String(selected))
 const origin='?'+params
 useEffect(()=>{
  if(previousStudy){
   const destination=new URLSearchParams(initial)
   destination.set('page','models')
   destination.set('phase','endgame')
   destination.delete('view')
   location.replace('?'+destination)
  }else if(mode==='opening'||catalog)history.replaceState(history.state,'',origin)
 },[previousStudy,initial,mode,catalog,origin])
 useEffect(()=>{
  if(previousStudy||practice||(mode==='opening'&&!path)||(mode!=='opening'&&!catalog))return
  const controller=new AbortController()
  let timer:ReturnType<typeof setTimeout>
  const query=new URLSearchParams({phase:explorer?ofPhase:mode,topic:currentTopic,scope,offset:String(offset),limit:String(pageSize)})
  if(color)query.set('color',color)
  if(player)query.set('player',player)
  if(path)query.set('path',path)
  if(explorer&&opening)query.set('opening',opening)
  setData(undefined);setError('');setPracticeError('')
  async function load(){
   try{
    const result=await api<Result>('/explorer/thematic-games?'+query,{signal:controller.signal})
    if(controller.signal.aborted)return
    if(offset>0&&!result.indexing&&!result.games.length){
     setOffset(Math.max(0,Math.floor((result.total-1)/pageSize)*pageSize))
     return
    }
    setData(result)
    setSelected(id=>result.games.some(g=>g.id===id)?id:result.games[0]?.id||0)
    if(result.indexing)timer=setTimeout(()=>void load(),1100)
   }catch(e){if(!controller.signal.aborted)setError(String(e))}
  }
  void load()
  return ()=>{controller.abort();clearTimeout(timer)}
 },[mode,explorer,ofPhase,opening,currentTopic,scope,color,player,path,offset,retry,practice,catalog,previousStudy])
 function reset(){setShowExample(false);setSelected(0);setOffset(0);setData(undefined)}
 async function start(game:Game,position:Position){
  if(lock.current)return
  lock.current=true;setStarting(true);setPracticeError('')
  try{
   const bot=await api<BotGame>('/bots/games',{method:'POST',body:JSON.stringify({fen:position.fen,human_color:game.model_color})})
   setPractice({bot,game,plan})
  }catch(e){setPracticeError(String(e))}
  finally{lock.current=false;setStarting(false)}
 }
 const marked=game&&position?(position===game&&game.squares.length?game.squares:modelSquares(position.fen,game.theme_color,displayedTopic)):[]
 const focus=marked.length?'Casas em destaque: '+marked.join(', ')+'. ':''
 const displayedMove=position===game&&game?.engine_move ? game.engine_move : position?.next_uci
 const displayedSan=position===game&&game?.engine_san ? game.engine_san : position?.next_san
 async function queueAnalysis(){
  if(queueing)return
  setQueueing(true);setQueueMessage('')
  try{
   const result=await api<{queued:number}>('/explorer/themes/analyze?'+new URLSearchParams({scope,opening,player}),{method:'POST'})
   setQueueMessage(result.queued?result.queued+' partidas na fila de Análise. Os temas entram na busca ao final.':'Nenhuma partida nova neste recorte para analisar.')
  }catch(e){setQueueMessage(String(e))}
  finally{setQueueing(false)}
 }
 if(mode==='opening'&&!path)return <p>Selecione uma linha em Aberturas para buscar partidas.</p>
 if(practice)return <Bots study={{game:practice.bot,title,players:practice.game.white+' × '+practice.game.black,plan:practice.plan,onBack:()=>setPractice(undefined)}}/>
 return <section className="model-library" aria-label="Estudo de partidas modelo">
  <div className="model-heading">
   {explorer?<h1>Partidas modelo</h1>:<h2>{mode==='endgame'?'Partidas modelo de finais':'Partidas modelo'}</h2>}
   {mode==='opening'&&<p>{line}</p>}
  </div>
  <div className={'model-filters'+(mode==='opening'?' model-filters-line':explorer?' model-filters-explorer':'')}>
   {mode!=='opening'&&<ModelFilter label="Tema da posição" selectedLabel={labels[currentTopic]??'Carregando…'} value={currentTopic} disabled={starting||!catalog} onChange={e=>{setTopic(e.target.value);setPlayer('');reset()}}>
    <ThemeOptions groups={groups}/></ModelFilter>}
   {explorer&&<>
    <ModelFilter label="Fase" selectedLabel={phaseOptions[ofPhase]} value={ofPhase} onChange={e=>{setOfPhase(e.target.value);setPlayer('');reset()}}>
     {Object.entries(phaseOptions).map(([value,label])=><option key={value} value={value}>{label}</option>)}
    </ModelFilter>
    <ModelFilter label="Abertura" selectedLabel={catalog?.openings.find(o=>o.key===opening)?.name??'Todas as aberturas'} value={opening} onChange={e=>{setOpening(e.target.value);setPlayer('');reset()}}>
     <option value="">Todas as aberturas</option>{catalog?.openings.map(o=><option key={o.key} value={o.key}>{o.name}</option>)}
    </ModelFilter>
   </>}
   <ModelFilter label="Acervo" selectedLabel={scopes[scope as keyof typeof scopes]} value={scope} disabled={starting} onChange={e=>{setScope(e.target.value);setPlayer('');reset()}}>
    {allowedScopes.map(([key,name])=><option key={key} value={key}>{name}</option>)}
   </ModelFilter>
   <ModelFilter label="Cor do modelo" selectedLabel={color?colorName[color as Color]:'Ambas as cores'} value={color} disabled={starting} onChange={e=>{setColor(e.target.value);setPlayer('');reset()}}><option value="">Ambas as cores</option><option value="white">Brancas</option><option value="black">Pretas</option></ModelFilter>
   <ModelFilter label="Jogador modelo" selectedLabel={player||'Todos os jogadores'} value={player} disabled={!data||starting} onChange={e=>{setPlayer(e.target.value);reset()}}><option value="">Todos os jogadores</option>{(data?.players||(player?[player]:[])).map(p=><option key={p}>{p}</option>)}</ModelFilter>
  </div>
  {catalogError&&<p role="alert">{catalogError}</p>}
  {(explorer||catalog?.engine_only.includes(currentTopic))&&<div className="toolbar model-search-actions">
   {currentTopic!=='fortress'&&<button disabled={queueing} onClick={()=>void queueAnalysis()}>Analisar até 5 com Stockfish</button>}
   <button onClick={()=>setRetry(n=>n+1)}>Atualizar busca</button>
   {currentTopic==='fortress'?<span>Este tema usa empates confirmados pelas tabelas de finais locais.</span>:
    catalog?.engine_only.includes(currentTopic)&&<span>Este tema usa análises do Stockfish ou tabelas de finais.</span>}
   {queueMessage&&<span role="status">{queueMessage}</span>}
  </div>}
  {error&&<p role="alert">Falha ao consultar o acervo. {error} <button onClick={()=>setRetry(n=>n+1)}>Tentar novamente</button></p>}
  {!data&&!error&&<p role="status">Buscando partidas…</p>}
  {data?.indexing&&<p role="status">Indexando o acervo local{data.pending!==null?' · '+data.pending.toLocaleString('pt-BR')+' partidas pendentes':''}.</p>}
  {data&&!game&&!data.indexing&&<div className="panel"><h3>Nenhuma partida neste recorte</h3><p>Altere os filtros para ampliar a busca.</p></div>}
  {game&&position&&data&&<div className="model-study">
   <div className="model-position">
    <div className="model-player"><i className={'model-stone '+(game.model_color==='white'?'black':'white')} aria-hidden="true"/>{game.model_color==='white'?game.black:game.white}</div>
    <Board fen={position.fen} flipped={game.model_color==='black'} markedSquares={marked} arrows={arrow&&displayedMove?[{from:displayedMove.slice(0,2),to:displayedMove.slice(2,4),kind:'reply'}]:[]}/>
    <div className="model-player"><i className={'model-stone '+game.model_color} aria-hidden="true"/><strong>{game.model_player}</strong>{game.master===1&&<small>Jogador modelo</small>}</div>
    <div className="model-board-caption"><span>Lance {position.fen.split(' ')[5]} · {position.fen.split(' ')[1]==='w'?'Brancas':'Pretas'} jogam</span>
    {displayedMove&&<label><input type="checkbox" checked={arrow} onChange={e=>{setArrow(e.target.checked);localStorage.setItem('cb.models.arrow',e.target.checked?'1':'0')}}/> {game.engine_move&&position===game?'Mostrar lance do Stockfish':'Mostrar lance da partida'}{arrow&&displayedSan?' · '+displayedSan:''}</label>}</div>
   </div>
   <div className="model-reading">
    <article className="model-plan"><h3>{title}</h3><small>{[game.site,game.year,game.eco,game.opening].filter(Boolean).join(' · ')}</small><p>{focus}{plan}</p>
     {game.example&&<div className="model-example">
      <ModelExample example={game.example} color={game.model_color} position={position} displayedMove={displayedMove} arrow={arrow}/>
      {game.example.ply!==game.ply&&<button aria-pressed={showExample} disabled={starting} onClick={()=>setShowExample(v=>!v)}>{showExample?'Voltar à posição do tema':'Ver posição deste lance'}</button>}
     </div>}
     <div className="model-actions"><a href={'?'+new URLSearchParams({game:String(game.id),ply:String(position.ply),perspective:game.model_color,return_to:origin})}>Ver partida</a>
      {game.playable&&<button className="primary-action" disabled={starting} onClick={()=>void start(game,position)}>{starting?'Preparando tabuleiro…':'Praticar contra o computador'}</button>}</div>
     {practiceError&&<p role="alert">{practiceError}</p>}
    </article>
    <div className="model-results"><h3>{data.total} {data.total===1?'partida encontrada':'partidas encontradas'}</h3>
     <ul>{data.games.map(g=><li key={g.id}><button disabled={starting} aria-pressed={g.id===game.id} onClick={()=>{setSelected(g.id);setShowExample(false)}}>
      <span><strong>{g.white} × {g.black}</strong><small>{[g.year||g.played_at?.slice(0,4),colorName[g.model_color]+' de '+g.model_player].filter(Boolean).join(' · ')}</small></span>
      <span className="model-score">{g.result}</span></button></li>)}</ul>
     {(offset>0||data.total>pageSize)&&<div className="model-pagination"><button disabled={!offset||starting} onClick={()=>{setShowExample(false);setOffset(o=>Math.max(0,o-pageSize))}}>Anteriores</button><span>{offset+1}–{offset+data.games.length}</span><button disabled={offset+pageSize>=data.total||starting} onClick={()=>{setShowExample(false);setOffset(o=>o+pageSize)}}>Próximas</button></div>}
    </div>
   </div>
  </div>}
 </section>
}
