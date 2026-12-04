import {useEffect,useState} from 'react'
import {createRoot} from 'react-dom/client'
import {Dashboard,Library,Import,Analysis,Training,Coach,Endgames,Repertoire,Woodpecker,Historical,Books,Bots,Tournaments} from './pages'
import MyProfile from './MyProfile'
import Events from './Events'
import Goals from './Goals'
import {gameLinkWithOrigin} from './navigation'
import {api} from './api'
import './style.css'
import './workspace.css'
import {Appearance} from './Board'
const pages={events:Events,profile:MyProfile,dashboard:Dashboard,library:Library,import:Import,analysis:Analysis,training:Training,coach:Coach,goals:Goals,endgames:Endgames,repertoire:Repertoire,woodpecker:Woodpecker,historical:Historical,books:Books,bots:Bots,tournaments:Tournaments}
const labels={events:'Eventos',profile:'Meu Perfil',dashboard:'Visão geral',library:'Partidas',import:'Importar',analysis:'Análise',training:'Treino',coach:'Treinador',goals:'Objetivos',endgames:'Finais',repertoire:'Aberturas',woodpecker:'Woodpecker',historical:'História',books:'Livros',bots:'Adversários',tournaments:'Torneios'}
type Page=keyof typeof pages;
const groups:{label:string,pages:Page[]}[]=[{label:'Meu xadrez',pages:['profile','dashboard','library','import','analysis']},{label:'Treinar',pages:['goals','training','coach','endgames','repertoire','woodpecker']},{label:'Estudar',pages:['historical','events','books']},{label:'Jogar',pages:['bots','tournaments']}]
const icons:Record<Page,string>={events:'🏆',profile:'♙',dashboard:'▤',library:'♟',import:'↓',analysis:'⌕',training:'♞',coach:'◎',goals:'◉',endgames:'♔',repertoire:'♜',woodpecker:'↻',historical:'♛',books:'▥',bots:'♚',tournaments:'⚑'}
type Theme='graphite'|'forest'|'slate'
const themeLabels:Record<Theme,string>={graphite:'Grafite',forest:'Verde',slate:'Ardósia'}
function pref(key:string){try{return localStorage.getItem(key)}catch{return null}}
function save(key:string,value:string){try{localStorage.setItem(key,value)}catch{}}
function initialPage():Page{const q=new URLSearchParams(location.search);if(q.has('game'))return 'library';if(q.has('exercise'))return 'training';if(q.has('coach'))return 'coach';if(q.has('cycle'))return 'woodpecker';if(q.has('bot'))return 'bots';const p=q.get('page');return p&&Object.prototype.hasOwnProperty.call(pages,p)?p as Page:'dashboard'}
type AutoStatus={enabled:boolean,total_added:number,accounts:{status:string}[]}
function SyncNotice({open}:{open:()=>void}){const [status,setStatus]=useState<AutoStatus>(),[unread,setUnread]=useState(0);useEffect(()=>{let live=true;let seen:number|undefined;let inFlight=false;async function check(){if(inFlight)return;inFlight=true;try{const s=await api<AutoStatus>('/auto-sync');if(!live)return;setStatus(s);if(seen!==undefined&&s.total_added>seen){const delta=s.total_added-seen;setUnread(n=>n+delta);window.dispatchEvent(new Event('ktk:new-games'))}seen=s.total_added}catch{}finally{inFlight=false}}void check();const timer=setInterval(check,15000);return()=>{live=false;clearInterval(timer)}},[]);if(!status?.enabled||!status.accounts.length)return null;return <button className="sync-notice" title="Sincronização automática de partidas" onClick={()=>{setUnread(0);open()}}>{unread?unread+' novas partidas':status.accounts.some(a=>a.status==='running')?'Sincronizando…':status.accounts.some(a=>a.status==='error')?'Sincronização pendente':'Auto-sync ativo'}</button>}
function App(){
 const [page,setPage]=useState<Page>(initialPage),[routeVersion,setRouteVersion]=useState(0),[compact,setCompact]=useState(()=>pref('cb.nav.compact')==='1'),[mobileOpen,setMobileOpen]=useState(false),[theme,setTheme]=useState<Theme>(()=>{const p=pref('cb.workspace.theme');return p&&Object.prototype.hasOwnProperty.call(themeLabels,p)?p as Theme:'graphite'})
 useEffect(()=>{const handler=()=>{setPage(initialPage());setRouteVersion(x=>x+1);setMobileOpen(false)};window.addEventListener('popstate',handler);return()=>window.removeEventListener('popstate',handler)},[])
 const Current=pages[page]
 function navigate(p:Page){if(p===page&&new URLSearchParams(location.search).get('page')===p){setMobileOpen(false);return}history.pushState(null,'',location.pathname+'?page='+p);setPage(p);setRouteVersion(x=>x+1);setMobileOpen(false);window.scrollTo(0,0)}
 function preserveGameOrigin(event:React.MouseEvent<HTMLElement>){const link=(event.target as Element).closest('a');if(!link)return;const href=gameLinkWithOrigin(link.href,location.search,page,location.href);if(href)link.href=href}
 return <div className={'shell workspace '+(compact?'nav-compact':'')} data-workspace-theme={theme}><aside className={mobileOpen?'nav-open':''}><div className="workspace-brand"><button className="brand" aria-label="Chess Builder · início" onClick={()=>navigate('dashboard')}><span className="brand-icon">♞</span><span className="brand-wordmark">Chess Builder<small>Estudo e desempenho</small></span></button><button className="nav-toggle" aria-label={compact?'Expandir navegação':'Recolher navegação'} onClick={()=>setCompact(v=>{save('cb.nav.compact',v?'0':'1');return !v})}>{compact?'»':'«'}</button></div><nav aria-label="Navegação principal">{groups.map(g=><div className="nav-group" key={g.label}><div className="nav-group-title">{g.label}</div>{g.pages.map(p=><button key={p} aria-label={labels[p]} title={labels[p]} aria-current={p===page?'page':undefined} onClick={()=>navigate(p)}><span className="nav-icon" aria-hidden="true">{icons[p]}</span><span className="nav-label">{labels[p]}</span></button>)}</div>)}</nav><footer>Biblioteca local · Stockfish</footer></aside><main onClickCapture={preserveGameOrigin}><header className="app-topbar"><button className="mobile-menu" aria-expanded={mobileOpen} onClick={()=>setMobileOpen(v=>!v)}>☰ Menu</button><div className="workspace-breadcrumb"><span>Chess Builder</span><span aria-hidden="true">/</span><strong>{labels[page]}</strong></div><div className="workspace-settings"><SyncNotice open={()=>navigate('import')}/><label className="workspace-theme"><span>Interface</span><select aria-label="Tema da interface" value={theme} onChange={e=>{const v=e.target.value as Theme;setTheme(v);save('cb.workspace.theme',v)}}>{Object.entries(themeLabels).map(([k,v])=><option key={k} value={k}>{v}</option>)}</select></label><Appearance/></div></header><Current key={routeVersion}/></main></div>
}
createRoot(document.getElementById('root')!).render(<App/>)
