import {useEffect,useRef,useState} from 'react'
import Board,{squares} from './Board'
import Bots from './Bots'
import type {BotGame} from './Bots'
import {api} from './api'
import './thematic-games.css'

type Phase='opening'|'middlegame'|'endgame'
type Color='white'|'black'
type Position={ply:number,fen:string,next_uci:string|null,next_san:string|null}
type Game=Position&{
 id:number,white:string,black:string,result:string,played_at:string|null,site?:string|null,year?:string|null,
 playable:boolean,master:number,squares:string[],model_color:Color,theme_color:Color,model_player:string,opening:string|null,eco:string|null,example:(Position&{label:string})|null
}
type Result={games:Game[],players:string[],total:number,indexing:boolean,pending:number|null}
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
const endgameStrategy=[['passed_pawn','Peão passado','Compare a atividade do rei com a possibilidade de avançar ou bloquear o peão.']]
const tactics=[
 ['pin','Cravada','Encontre o lance que alinha uma peça adversária com seu rei.'],
 ['fork','Garfo','Procure um lance de cavalo ou de peão que ataque duas peças ao mesmo tempo.'],
 ['discovered_check','Xeque descoberto','Procure a peça que pode sair da linha para abrir um xeque.'],
]
type Kind='material'|'strategy'|'tactics'
const kinds:Record<Kind,string>={material:'Material',strategy:'Estratégia',tactics:'Tática'}
const pages={opening:'repertoire',middlegame:'training',endgame:'endgames'}
const counterplans:Record<string,string>={
 hanging_pawns:'Procure pressionar a dupla com as peças. Se um peão avançar, examine a casa que ele deixou e se o outro peão pode ser bloqueado.',
 isolated_queen_pawn:'Tente ocupar a casa à frente do peão isolado e dobrar a pressão sobre a coluna d. Antes de trocar peças, verifique se o peão pode avançar.',
 bishop_pair:'Procure postos avançados protegidos para os cavalos. Observe se é possível fechar o centro ou trocar um dos bispos antes que as diagonais se abram.'
}
const colorName={white:'Brancas',black:'Pretas'}
const pageSize=12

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

export default function ThematicGames({phase}:{phase:Phase}){
 const [initial]=useState(()=>new URLSearchParams(location.search))
 const initialTopic=initial.get('topic')
 const allowed:Kind[]=phase==='endgame'?['material','strategy','tactics']:['strategy','tactics']
 const [kind,setKind]=useState<Kind>(()=>tactics.some(([key])=>key===initialTopic)?'tactics':
  phase==='endgame'&&initialTopic!=='passed_pawn'?'material':'strategy')
 const defaultTopic=phase==='opening'?'line':phase==='middlegame'?'hanging_pawns':'bishop_knight_vs_knights'
 const [topic,setTopic]=useState(()=>phase==='opening'?'line':initialTopic||defaultTopic)
 const choices=kind==='tactics'?tactics:phase==='middlegame'?topics.middlegame:kind==='material'?topics.endgame:endgameStrategy
 const currentTopic=phase==='opening'?'line':choices.some(([key])=>key===topic)?topic:choices[0][0]
 const [scope,setScope]=useState(initial.get('scope')==='all'?'all':'masters')
 const [color,setColor]=useState(['white','black'].includes(initial.get('color')||'')?initial.get('color')!:''),[player,setPlayer]=useState(initial.get('player')||'')
 const path=phase==='opening'?initial.get('path')||'':''
 const line=initial.get('line')||'Linha selecionada'
 const [offset,setOffset]=useState(()=>{const n=Number(initial.get('offset'));return Number.isSafeInteger(n)&&n>0?n:0})
 const [selected,setSelected]=useState(Number(initial.get('selected'))||0)
 const [showExample,setShowExample]=useState(initial.get('moment')==='example')
 const [arrow,setArrow]=useState(()=>localStorage.getItem('cb.models.arrow')==='1')
 const [data,setData]=useState<Result>(),[error,setError]=useState(''),[retry,setRetry]=useState(0)
 const [starting,setStarting]=useState(false),[practice,setPractice]=useState<{bot:BotGame,game:Game,plan:string}>(),[practiceError,setPracticeError]=useState('')
 const lock=useRef(false)
 const [,title,typicalPlan]=phase==='opening'?['line',line,'Navegue pelos lances seguintes para estudar a continuação.']:choices.find(([key])=>key===currentTopic)!
 const game=data?.games.find(g=>g.id===selected)||data?.games[0]
 const position=showExample&&game?.example?game.example:game
 const plan=game&&game.theme_color!==game.model_color?(counterplans[currentTopic]||typicalPlan):typicalPlan
 const params=new URLSearchParams({page:pages[phase],view:'models',topic:currentTopic})
 if(scope==='all')params.set('scope',scope)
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
 useEffect(()=>{history.replaceState(history.state,'',origin)},[origin])
 useEffect(()=>{
  if(practice||(phase==='opening'&&!path))return
  const controller=new AbortController()
  let timer:ReturnType<typeof setTimeout>
  const query=new URLSearchParams({phase,topic:currentTopic,scope,offset:String(offset),limit:String(pageSize)})
  if(color)query.set('color',color)
  if(player)query.set('player',player)
  if(path)query.set('path',path)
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
 },[phase,currentTopic,scope,color,player,path,offset,retry,practice])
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
 const marked=game&&position?(position===game&&game.squares.length?game.squares:modelSquares(position.fen,game.theme_color,currentTopic)):[]
 const focus=marked.length?'Casas em destaque: '+marked.join(', ')+'. ':''
 if(phase==='opening'&&!path)return <p>Selecione uma linha em Aberturas para buscar partidas.</p>
 if(practice)return <Bots study={{game:practice.bot,title,players:practice.game.white+' × '+practice.game.black,plan:practice.plan,onBack:()=>setPractice(undefined)}}/>
 return <section className="model-library" aria-label="Estudo de partidas modelo">
  <div className="model-heading"><h2>Partidas modelo</h2>{phase==='opening'&&<p>{line}</p>}</div>
  {phase!=='opening'&&<div className="toolbar training-tabs" aria-label="Tipo de tema">
   {allowed.map(key=><button key={key} aria-pressed={kind===key} disabled={starting} onClick={()=>{setKind(key);setPlayer('');reset()}}>{kinds[key]}</button>)}
  </div>}
  <div className={'model-filters'+(phase==='opening'?' model-filters-line':'')}>
   {phase!=='opening'&&<label>Tema da posição<select value={currentTopic} disabled={starting} onChange={e=>{setTopic(e.target.value);setPlayer('');reset()}}>{choices.map(([key,label])=><option key={key} value={key}>{label}</option>)}</select></label>}
   <label>Acervo<select value={scope} disabled={starting} onChange={e=>{setScope(e.target.value);setPlayer('');reset()}}><option value="masters">Grandes mestres e campeões</option><option value="all">Todas as partidas</option></select></label>
   <label>Cor do modelo<select value={color} disabled={starting} onChange={e=>{setColor(e.target.value);setPlayer('');reset()}}><option value="">Ambas as cores</option><option value="white">Brancas</option><option value="black">Pretas</option></select></label>
   <label>Jogador modelo<select value={player} disabled={!data||starting} onChange={e=>{setPlayer(e.target.value);reset()}}><option value="">Todos os jogadores</option>{(data?.players||(player?[player]:[])).map(p=><option key={p}>{p}</option>)}</select></label>
  </div>
  {error&&<p role="alert">Falha ao consultar o acervo. {error} <button onClick={()=>setRetry(n=>n+1)}>Tentar novamente</button></p>}
  {!data&&!error&&<p role="status">Buscando partidas…</p>}
  {data?.indexing&&<p role="status">Indexando o acervo local{data.pending!==null?' · '+data.pending.toLocaleString('pt-BR')+' partidas pendentes':''}.</p>}
  {data&&!game&&!data.indexing&&<div className="panel"><h3>Nenhuma partida neste recorte</h3><p>Altere os filtros para ampliar a busca.</p></div>}
  {game&&position&&data&&<div className="model-study">
   <div className="model-position">
    <div className="model-player"><i className={'model-stone '+(game.model_color==='white'?'black':'white')} aria-hidden="true"/>{game.model_color==='white'?game.black:game.white}</div>
    <Board fen={position.fen} flipped={game.model_color==='black'} markedSquares={marked} arrows={arrow&&position.next_uci?[{from:position.next_uci.slice(0,2),to:position.next_uci.slice(2,4),kind:'reply'}]:[]}/>
    <div className="model-player"><i className={'model-stone '+game.model_color} aria-hidden="true"/><strong>{game.model_player}</strong>{game.master===1&&<small>Jogador modelo</small>}</div>
    <div className="model-board-caption"><span>Lance {position.fen.split(' ')[5]} · {position.fen.split(' ')[1]==='w'?'Brancas':'Pretas'} jogam</span>
    {position.next_uci&&<label><input type="checkbox" checked={arrow} onChange={e=>{setArrow(e.target.checked);localStorage.setItem('cb.models.arrow',e.target.checked?'1':'0')}}/> Mostrar lance da partida{arrow&&position.next_san?' · '+position.next_san:''}</label>}</div>
   </div>
   <div className="model-reading">
    <article className="model-plan"><h3>{title}</h3><small>{[game.site,game.year,game.eco,game.opening].filter(Boolean).join(' · ')}</small><p>{focus}{plan}</p>
     {game.example&&<div className="model-example">
      <strong>{game.example.label} · {game.example.fen.split(' ')[5]}{game.model_color==='white'?'.':'…'} {game.example.next_san}</strong>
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
