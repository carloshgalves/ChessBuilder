type Edge = {uci: string, san: string}
export type CatalogLine = {name: string, path: string[], sans?: string[], variant_plies?: number}
export type Family = {key: string, name: string, lines: number, aliases: string[], variations: CatalogLine[]}
export type Variant = {name: string, path: string[]}

export function startsWithPath<T>(line: T[], prefix: T[]): boolean {
 return prefix.length <= line.length && prefix.every((move, i) => line[i] === move)
}

export function commonPrefix(paths: string[][]): string[] {
 const [first = []] = paths
 let end = 0
 while (end < first.length && paths.every(p => p[end] === first[end])) end++
 return first.slice(0, end)
}

function branchPoint(path: string[], others: string[][]): string[] {
 if (!others.length) return path
 const shared = Math.max(...others.map(other => commonPrefix([path, other]).length))
 return path.slice(0, shared + 1)
}

export function variantGroups(lines: CatalogLine[]): Variant[] {
 const grouped = new Map<string, CatalogLine[]>()
 for (const line of lines) {
  const key = line.name.split(' — ')[0]
  const group = grouped.get(key) || []
  group.push(line)
  grouped.set(key, group)
 }
 return Array.from(grouped, ([key, group]) => {
  const name = key === 'Avanço' ? 'Variante do Avanço' : key
  const prefix = commonPrefix(group.map(line => line.path))
  if (group.length === 1) {
   const [line] = group
   const others = lines.filter(other => other !== line).map(other => other.path)
   const path = line.variant_plies ? line.path.slice(0, line.variant_plies) : branchPoint(prefix, others)
   return [{name, path}]
  }
  const sublines = group.map(line => ({
   name: name + line.name.slice(key.length),
   path: branchPoint(line.path, group.filter(other => other !== line).map(other => other.path)),
  }))
  return [{name, path: prefix}, ...sublines]
 }).flat()
}

function normalizeName(value: string): string {
 return value.normalize('NFD').replace(/\p{M}/gu, '').toLowerCase().replace(/[^a-z0-9]+/g, ' ').trim()
}

type OpeningMatch = {family: string, name: string, path: string[]}

export function searchOpenings(families: Family[], query: string): OpeningMatch[] {
 const words = normalizeName(query).split(' ').filter(Boolean)
 if (!words.length) return []
 const moves = query.replace(/\d+\s*[.…]+/g, '').trim().toLowerCase().split(/\s+/)
 const matchesName = (name: string) => words.every(word => normalizeName(name).includes(word))
 return families.flatMap(family => {
  const root = commonPrefix(family.variations.map(line => line.path))
  const names = [family.name, ...family.aliases].join(' ')
  if (matchesName(names)) return [{family: family.key, name: family.name, path: root}]
  const line = family.variations.find(({path, sans = []}) =>
   startsWithPath(path, moves) ||
   startsWithPath(sans.map(san => san.toLowerCase()), moves) ||
   startsWithPath(sans.map(san => san.replace(/^[KQRBN]/, piece => 'RDTBC'['KQRBN'.indexOf(piece)]).toLowerCase()), moves))
  if (line) {
   const path = moves.length > root.length ? line.path.slice(0, moves.length) : root
   return [{family: family.key, name: family.name, path}]
  }
  return variantGroups(family.variations).filter(variant => matchesName(names + ' ' + variant.name))
   .map(variant => ({family: family.key, name: family.name + ' · ' + variant.name, path: variant.path}))
 })
}

export function moveLabel(san: string, ply: number) {
 return Math.floor(ply / 2) + 1 + (ply % 2 ? '… ' : '. ') + san
}

export function modelLineUrl(family: string, familyName: string, variant: string, path: string[], sans: string[]) {
 const moves = sans.map((san, i) => i % 2 ? san : moveLabel(san, i)).join(' ')
 const line = [familyName, variant, moves].filter(Boolean).join(' · ')
 const query = new URLSearchParams({page: 'repertoire', view: 'models', family, path: path.join(' '), line})
 if (variant) query.set('variant', variant)
 return '?' + query
}

export function editModelLineUrl(search: string) {
 const current = new URLSearchParams(search)
 const next = new URLSearchParams({page: 'repertoire'})
 for (const key of ['family', 'variant', 'path']) {
  const value = current.get(key)
  if (value !== null) next.set(key, value)
 }
 return '?' + next
}

type Props = {
 variants: Variant[], variant: string, sans: string[], branches: Edge[], busy: boolean,
 onVariant: (variant: Variant | undefined) => void, onPly: (ply: number) => void, onMove: (uci: string) => void
}

export default function OpeningLineControls({variants, variant, sans, branches, busy, onVariant, onPly, onMove}: Props) {
 return <>
  <h3>Variantes principais</h3>
  <label>Variante<select disabled={busy} value={variant} onChange={e => onVariant(variants.find(v => v.name === e.target.value))}>
   <option value="">Todas as variantes</option>{variants.map(v => <option key={v.name}>{v.name}</option>)}
  </select></label>
  {sans.length > 0 && <div className="toolbar" aria-label="Lances da linha">
   {sans.map((san, i) => <button key={i} disabled={busy} onClick={() => onPly(i + 1)}>{moveLabel(san, i)}</button>)}
  </div>}
  {branches.length > 0 && <>
   <h3>Continuações do catálogo</h3>
   <div className="toolbar">
    {branches.map(({uci, san}) => <button key={uci} disabled={busy} onClick={() => onMove(uci)}>{moveLabel(san, sans.length)}</button>)}
   </div>
  </>}
 </>
}
