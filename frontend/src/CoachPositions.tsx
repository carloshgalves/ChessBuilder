import {useEffect,useId,useRef,useState} from 'react'
import Board from './Board'
import {api} from './api'

export type ObservedPosition = {
  game_id: number, ply: number, move_number: number, san: string,
  color: 'white' | 'black', opponent: string, failed: boolean, cp_loss: number | null,
  perspective?: 'own' | 'opponent',
  outcome?: 'punished' | 'unpunished' | 'unknown', response?: {ply:number,san:string} | null,
}

const moveLabel = (p: ObservedPosition) => p.move_number + (p.color === 'white' ? '. ' : '… ') + p.san
const statusLabel = (p: ObservedPosition) => p.outcome
  ? {punished:'Punido',unpunished:'Não punido',unknown:'Sem confirmação'}[p.outcome]
  : p.failed ? 'Falha' : 'Acerto'

export function PositionsDialog({title,summary,children,onClose}: {
  title:string,summary:string,children:React.ReactNode,onClose:()=>void,
}) {
  const ref = useRef<HTMLDialogElement>(null)
  const heading = useId()
  useEffect(() => {ref.current?.showModal()}, [])
  return <dialog className="coach-positions" ref={ref} aria-labelledby={heading} onClose={onClose}>
    <div className="coach-positions-heading">
      <div><h2 id={heading}>{title}</h2><p>{summary}</p></div>
      <form method="dialog"><button autoFocus>Fechar</button></form>
    </div>
    {children}
  </dialog>
}

function PositionPreview({position}: {position: ObservedPosition}) {
  const [fen,setFen] = useState<string>()
  const [error,setError] = useState(false)
  useEffect(() => {
    const controller = new AbortController()
    const {signal} = controller
    void api<{fen: string}>('/explore/position', {
      method: 'POST', signal,
      body: JSON.stringify({game_id: position.game_id, ply: position.ply - 1}),
    }).then(data => {
      if (!signal.aborted) setFen(data.fen)
    }).catch(() => {
      if (!signal.aborted) setError(true)
    })
    return () => controller.abort()
  }, [position.game_id, position.ply])

  const gameLink = '?' + new URLSearchParams({game: String(position.game_id), ply: String(position.ply), perspective: position.color})
  const opponentMove = position.perspective === 'opponent'
  return <div className="coach-position-preview">
    <h3>{statusLabel(position)} {opponentMove?'de':'contra'} {position.opponent}</h3>
    <p>{position.outcome ? 'Lance do erro' : opponentMove?'Lance do adversário':'Você jogou'} <strong>{moveLabel(position)}</strong> · {position.color === 'white' ? 'Brancas' : 'Pretas'}</p>
    {position.outcome && <p>Resposta na partida · {position.response?.san ?? 'Sem resposta registrada'}</p>}
    {position.cp_loss !== null && <p>Perda no lance · {position.cp_loss.toLocaleString('pt-BR')} cp</p>}
    <p>Posição antes do lance</p>
    <div className="coach-position-board">
      {fen ? <Board fen={fen} flipped={position.color === 'black'} steady/> : error
        ? <p role="alert">Não foi possível carregar o tabuleiro.</p>
        : <p role="status">Carregando posição…</p>}
    </div>
    <a href={gameLink} target="_blank" rel="noreferrer">Rever lance na partida (nova aba)</a>
  </div>
}

export default function CoachPositions({title,positions,failures,summary,onClose}: {
  title: string, positions: ObservedPosition[], failures?: number, summary?:string,onClose: () => void,
}) {
  const [selected,setSelected] = useState(0)
  const position = positions[selected]
  return <PositionsDialog title={title} onClose={onClose}
    summary={summary ?? (positions.length + ' posições · ' + (positions.length - (failures ?? 0)) + ' acertos · ' + failures + ' falhas')}>
    <div className="coach-positions-grid">
      <ul aria-label="Posições do recorte">
        {positions.map((p,i) => <li key={p.game_id + ':' + p.ply}>
          <button aria-pressed={i === selected} onClick={() => setSelected(i)}>
            <span><strong>{moveLabel(p)}</strong><small>Contra {p.opponent}</small></span>
            <span className="coach-position-result" data-failed={p.outcome ? p.outcome === 'unpunished' : p.failed}>{statusLabel(p)}</span>
          </button>
        </li>)}
      </ul>
      <PositionPreview key={position.game_id + ':' + position.ply} position={position}/>
    </div>
  </PositionsDialog>
}
