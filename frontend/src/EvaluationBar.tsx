import './replay.css'

type Score = {cp: number | null, mate: number | null}

export function candidateScore(score: Score, perspective: string, centipawns = false) {
  const sign = perspective === 'white' ? 1 : -1
  if (score.mate != null) return (score.mate * sign < 0 ? '−' : '+') + 'M' + Math.abs(score.mate)
  if (score.cp == null) return '—'
  const whiteScore = score.cp * sign
  return (whiteScore > 0 ? '+' : '') + (centipawns ? whiteScore + ' cp' : (whiteScore / 100).toFixed(2))
}

export function whiteShare(score: Score | undefined, perspective: string) {
  if (!score) return 50
  const sign = perspective === 'white' ? 1 : -1
  if (score.mate != null) return score.mate * sign > 0 ? 100 : 0
  return score.cp == null ? 50 : 50 + 50 * Math.tanh(sign * score.cp / 400)
}

export default function EvaluationBar({score, perspective = 'white', flipped, centipawns}: {
  score?: Score, perspective?: string, flipped: boolean, centipawns?: boolean
}) {
  const white = whiteShare(score, perspective)
  const value = score ? candidateScore(score, perspective, centipawns) : '—'
  return <div className="analysis-eval" data-top-color={flipped ? 'white' : 'black'}
    aria-label={'Avaliação ' + (score ? value : 'indisponível')}>
    <div style={{height: (flipped ? white : 100 - white) + '%'}}/>
    <span>{value}</span>
  </div>
}
