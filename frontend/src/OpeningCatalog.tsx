import {useEffect, useState} from 'react'
import Board from './Board'
import PuzzleSession from './PuzzleSession'
import PositionExplorer from './PositionExplorer'
import OpeningLineControls, {
 commonPrefix, modelLineUrl, searchOpenings, startsWithPath, variantGroups,
 type CatalogLine, type Family, type Variant,
} from './OpeningModelGames'
import {api} from './api'

type Edge = {uci: string, san: string, to: string}
type Catalog = {key: string, name: string, color: string, lines: CatalogLine[], nodes: Record<string, {moves: Record<string, Edge>}>}
type Position = {fen: string, sans: string[], legal_moves: string[], key: string}
type Repertoire = {id: number, name: string, color: string}
type Selection = {family: string, path?: string[], variant?: string}
const post = <T,>(path: string, body: object) => api<T>('/opening-catalog' + path, {method: 'POST', body: JSON.stringify(body)})

export default function OpeningCatalog({repertoires, onSaved}: {
 repertoires: Repertoire[], onSaved: (id: number) => Promise<void>
}) {
 const [selection, setSelection] = useState<Selection>(() => {
  const query = new URLSearchParams(location.search)
  return {
   family: query.get('family') || 'caro-kann',
   path: query.get('path')?.split(/\s+/).filter(Boolean),
   variant: query.get('variant') || undefined,
  }
 })
 const [families, setFamilies] = useState<Family[]>([])
 const [catalog, setCatalog] = useState<Catalog>()
 const [pos, setPos] = useState<Position>()
 const [path, setPath] = useState<string[]>([])
 const [selected, setSelected] = useState('')
 const [promotions, setPromotions] = useState<string[]>([])
 const [search, setSearch] = useState('')
 const [busy, setBusy] = useState(true)
 const [error, setError] = useState('')
 const [name, setName] = useState('')
 const [rid, setRid] = useState(0)
 const [color, setColor] = useState('black')
 const [flipped, setFlipped] = useState(true)
 const [message, setMessage] = useState('')
 const [practiceIds, setPracticeIds] = useState<number[]>([])
 const [showExplorer, setShowExplorer] = useState(false)

 useEffect(() => {
  const controller = new AbortController()
  void api<Family[]>('/opening-catalog', {signal: controller.signal}).then(setFamilies)
   .catch(e => { if (!controller.signal.aborted) setError(String(e)) })
  return () => controller.abort()
 }, [])

 useEffect(() => {
  let active = true
  setBusy(true)
  setCatalog(undefined)
  setPos(undefined)
  setError('')
  async function load() {
   const c = await api<Catalog>('/opening-catalog/family/' + encodeURIComponent(selection.family))
   const chosen = selection.variant && variantGroups(c.lines).find(v => v.name === selection.variant)
   const next = selection.path ?? (chosen ? chosen.path : commonPrefix(c.lines.map(line => line.path)))
   const p = await post<Position>('/position', {path: next})
   if (!active) return
   setCatalog(c)
   setPos(p)
   setPath(next)
   setSelected('')
   setPromotions([])
   setRid(0)
   setName('Meu repertório · ' + c.name)
   setColor(c.color)
   setFlipped(c.color === 'black')
   setMessage('')
  }
  void load().catch(e => { if (active) setError(String(e)) }).finally(() => { if (active) setBusy(false) })
  return () => { active = false }
 }, [selection])

 const variants = catalog ? variantGroups(catalog.lines) : []
 const root = catalog ? commonPrefix(catalog.lines.map(line => line.path)) : []
 const variant = variants.reduce<Variant | undefined>((current, candidate) => {
  if (!startsWithPath(path, candidate.path) || candidate.path.length <= (current?.path.length ?? root.length)) return current
  return candidate
 }, undefined)?.name || ''

 useEffect(() => {
  if (busy || catalog?.key !== selection.family || !pos) return
  const query = new URLSearchParams({page: 'repertoire', family: selection.family, path: path.join(' ')})
  if (variant) query.set('variant', variant)
  history.replaceState(history.state, '', '?' + query)
 }, [busy, catalog, pos, selection.family, variant, path])

 async function run(fn: () => Promise<void>) {
  if (busy) return
  setBusy(true)
  setError('')
  try { await fn() }
  catch (e) { setError(String(e)) }
  finally { setBusy(false) }
 }

 async function go(next: string[]) {
  const p = await post<Position>('/position', {path: next})
  setPos(p)
  setPath(next)
  setSelected('')
  setPromotions([])
  setMessage('')
 }

 function navigate(next: string[]) {
  void run(() => go(next))
 }

 function chooseFamily(next: Selection) {
  setSearch('')
  if (catalog?.key === next.family && next.path) {
   navigate(next.path)
   return
  }
  setBusy(true)
  setSelection(next)
 }

 function move(from: string, to: string) {
  if (busy || !pos) return
  const moves = pos.legal_moves.filter(m => m.startsWith(from + to))
  if (moves.length > 1) setPromotions(moves)
  if (moves.length === 1) navigate([...path, moves[0]])
 }

 function square(s: string) {
  if (busy || !pos) return
  if (selected && pos.legal_moves.some(m => m.startsWith(selected + s))) {
   move(selected, s)
   return
  }
  setSelected(pos.legal_moves.some(m => m.startsWith(s)) ? s : '')
  setPromotions([])
 }

 const matches = searchOpenings(families, search)
 const related = path.length > 1 ? searchOpenings(families, path.join(' ')).filter(match => match.family !== catalog?.key) : []
 const lines = catalog?.lines.filter(line => startsWithPath(line.path, path)) ?? []
 const edges = pos && catalog ? Object.values(catalog.nodes[pos.key]?.moves ?? {}) : []
 const branches = edges.filter(edge => lines.some(line => line.path[path.length] === edge.uci))

 if (practiceIds.length) return <PuzzleSession ids={practiceIds} onExit={() => setPracticeIds([])}
  onDone={() => { setPracticeIds([]); setMessage('Série de aberturas concluída.') }}/>

 return <div className="panel">
  <h2>Catálogo de aberturas</h2>
  <div className="toolbar">
   <label>Abertura / defesa<select disabled={busy || !families.length} value={selection.family}
    onChange={e => chooseFamily({family: e.target.value})}>
    {families.map(f => <option key={f.key} value={f.key}>{f.name} ({f.lines} linhas)</option>)}
   </select></label>
   <label>Buscar abertura ou variante<input type="search" value={search} disabled={!families.length}
    placeholder="Ex.: Najdorf ou e4 e5" onChange={e => setSearch(e.target.value)}/></label>
  </div>
  {search.trim() && (matches.length ? <div className="toolbar" aria-label="Resultados da busca">
   {matches.map(match => <button key={match.family + match.name} disabled={busy}
    onClick={() => chooseFamily(match)}>{match.name}</button>)}
  </div> : <p role="status">Nenhuma abertura ou variante encontrada.</p>)}
  {error && <p role="alert">{error}</p>}
  {busy && !pos && <p role="status">Carregando linhas…</p>}
  {catalog && pos && <div className="review-grid">
   <div>
    <Board fen={pos.fen} flipped={flipped} legalMoves={pos.legal_moves} onSquare={square} onMove={move}
     selected={selected} targets={selected ? pos.legal_moves.filter(m => m.startsWith(selected)).map(m => m.slice(2, 4)) : []}
     last={path.length ? [path.at(-1)!.slice(0, 2), path.at(-1)!.slice(2, 4)] : []}/>
    <div className="toolbar">
     <button disabled={busy || !path.length} onClick={() => navigate([])}>⏮ Início</button>
     <button disabled={busy || !path.length} onClick={() => navigate(path.slice(0, -1))}>‹ Voltar lance</button>
     <button onClick={() => setFlipped(v => !v)}>Inverter tabuleiro</button>
    </div>
    {promotions.map(m => <button disabled={busy} key={m} onClick={() => navigate([...path, m])}>Promover: {m[4]}</button>)}
   </div>
   <div>
    <OpeningLineControls variants={variants} variant={variant} sans={pos.sans} branches={branches} busy={busy}
     onVariant={v => navigate(v?.path ?? root)} onPly={ply => navigate(path.slice(0, ply))}
     onMove={uci => navigate([...path, uci])}/>
    {related.length > 0 && <>
     <h3>Outras aberturas nesta sequência</h3>
     <div className="toolbar">
      {related.map(match => <button key={match.family} disabled={busy}
       onClick={() => chooseFamily(match)}>{match.name}</button>)}
     </div>
    </>}
    <p>{lines.length ? `${lines.length} ${lines.length === 1 ? 'linha disponível' : 'linhas disponíveis'} para treino.`
     : 'Esta sequência está fora das linhas de treino do catálogo.'}</p>
    <div className="toolbar">
     <button className="primary-action" disabled={busy || !lines.length}
      onClick={() => void run(async () => {
       const result = await post<{item_ids: number[]}>('/family/' + catalog.key + '/practice', {path, color})
       setPracticeIds(result.item_ids)
      })}>Treinar no tabuleiro</button>
     <button disabled={busy || !path.length}
      onClick={() => location.assign(modelLineUrl(catalog.key, catalog.name, variant, path, pos.sans))}>Ver partidas desta linha</button>
    </div>
    {message && <p role="status">{message}</p>}
    <h3>Salvar linha no repertório pessoal</h3>
    <label>Destino<select value={rid} onChange={e => {
     const id = Number(e.target.value)
     const repertoire = repertoires.find(x => x.id === id)
     setRid(id)
     setName(repertoire?.name ?? 'Meu repertório · ' + catalog.name)
     setColor(repertoire?.color ?? catalog.color)
    }}>
     <option value={0}>Novo repertório</option>
     {repertoires.map(r => <option key={r.id} value={r.id}>{r.name}</option>)}
    </select></label>
    {!rid && <>
     <label>Nome<input value={name} onChange={e => setName(e.target.value)}/></label>
     <label>Cor<select value={color} onChange={e => setColor(e.target.value)}>
      <option value="black">Pretas</option><option value="white">Brancas</option>
     </select></label>
    </>}
    <button disabled={busy || !path.length || !name.trim()} onClick={() => void run(async () => {
     const r = await post<{id: number}>('/save', {path, name, color, repertoire_id: rid || null})
     await onSaved(r.id)
     setRid(r.id)
     setMessage('Linha salva no repertório pessoal.')
    })}>Salvar linha</button>
   </div>
  </div>}
  {pos && <details onToggle={e => setShowExplorer(e.currentTarget.open)}>
   <summary>Frequências e resultados nesta posição</summary>
   {showExplorer && <PositionExplorer initialFen={pos.fen}
    onNavigate={uci => { if (pos.legal_moves.includes(uci)) navigate([...path, uci]) }}/>}
  </details>}
 </div>
}
