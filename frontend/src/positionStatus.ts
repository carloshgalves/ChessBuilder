export type PositionStatus = {
  turn: 'white' | 'black'
  check: boolean
  result: string | null
  termination: string | null
}

const drawReasons: Record<string, string> = {
  STALEMATE: 'afogamento',
  INSUFFICIENT_MATERIAL: 'material insuficiente',
  SEVENTYFIVE_MOVES: 'regra dos 75 lances',
  FIVEFOLD_REPETITION: 'repetição quíntupla',
}

export function positionLabel({turn, check, result, termination}: PositionStatus) {
  if (termination === 'CHECKMATE') {
    return 'Xeque-mate · ' + (turn === 'white' ? 'Pretas vencem' : 'Brancas vencem')
  }
  if (result === '1/2-1/2') {
    const reason = termination && drawReasons[termination]
    return reason ? 'Empate por ' + reason : 'Empate'
  }
  return (turn === 'white' ? 'Brancas jogam' : 'Pretas jogam') + (check ? ' · Xeque' : '')
}
