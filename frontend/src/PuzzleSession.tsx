import { useEffect, useRef, useState } from 'react'
import Board from './Board'
import { api } from './api'
import EvaluationBar from './EvaluationBar'
import {personalTactics} from './personalTactics'
import './replay.css'
export type ExerciseItem = {
  id: number
  source: string
  kind: string
  themes: string[]
  fen: string
  turn: string
  game_id?: number | null
  ply?: number | null
}
type Score = { cp: number | null; mate: number | null; pv: string[] }
type Evaluation = { fen: string; turn: string; candidates: Score[] }
type Attempt = {
  started_at?: string
  elapsed_ms?: number | null
  clock?: {minutes: number; deadline: string; expired: number}
  history: { uci: string; san: string; move_number: number; color: string }[]
  positions: string[]
  invalid_reason?: string
  completion_reason?: string
  solution_source?: 'author' | 'engine' | null
  solution_page?: number | null
  title?: string | null
  id: number
  item: ExerciseItem
  fen: string
  answers: string[]
  answer_san: string[]
  start_move_number: number
  start_turn: string
  last_move: string | null
  status: string
  correct: number | null
  hints: number
  legal_moves: string[]
  mistakes: { ply: number; uci: string; san: string }[]
  feedback?: string
  wrong_move?: string
  solution_san?: string[][]
  solution_positions?: string[][]
  solutions?: string[][]
  origin?: {
    white: string
    black: string
    move_number: number
    event?: string
    year?: string
  }
  objective?: string
  theory?: string
  move_feedback?: { san: string; outcome: string | null }
  evidence?: { historical_san?: string; note?: string; material_id?: number }
}
export type Tactic = {id:number,adaptive:{pool:'local'|'lichess',puzzle:number,rating:number,target:number,samples:number}}
type Props = {
  ids: number[]
  continuous?: {
    first:Tactic
    seen:number[]
    attemptId?:number
    next:(seen:number[],after:number)=>Promise<Tactic|null>
    checkpoint?:(current:Tactic,seen:number[],attemptId:number)=>void
  }
  mode?: 'cycle' | 'session' | 'free'
  contextId?: number
  hideContext?: boolean
  onDone?: () => void
  onExit?: () => void
  exitLabel?: string
}
const defaultMinutes = () => {
  const value = Number(localStorage.getItem('cb.training.move-minutes'))
  return Number.isInteger(value) && value >= 1 && value <= 120 ? value : 5
}
function clockText(ms: number) {
  const seconds = Math.max(0, Math.floor(ms / 1000))
  return Math.floor(seconds / 60) + ':' + (seconds % 60).toString().padStart(2, '0')
}
export default function PuzzleSession({
  ids,
  continuous,
  mode = 'free',
  contextId,
  hideContext = false,
  onDone,
  onExit,
  exitLabel = 'Voltar',
}: Props) {
  const [picked,setPicked]=useState(continuous?.seen??ids)
  const [tactic,setTactic]=useState(continuous?.first)
  const total=ids.length
  const [index, setIndex] = useState(continuous ? continuous.seen.length - 1 : 0),
    [a, setA] = useState<Attempt>(),
    [selected, setSelected] = useState(''),
    [hintFrom, setHintFrom] = useState(''),
    [hintTo, setHintTo] = useState(''),
    [hintText, setHintText] = useState(''),
    [error, setError] = useState(''),
    [busy, setBusy] = useState(false),
    [promotions, setPromotions] = useState<string[]>([]),
    [cursor, setCursor] = useState<number | null>(null),
    [solutionLine, setSolutionLine] = useState<number | null>(null),
    [showBar, setShowBar] = useState(
      () => localStorage.getItem('ktk.training.bar') === '1',
    ),
    [evaluation, setEvaluation] = useState<Evaluation>(),
    [evalError, setEvalError] = useState('')
  const lock = useRef(false)
  const [timed, setTimed] = useState(() => localStorage.getItem('cb.training.timed') === '1')
  const [minutes, setMinutes] = useState(defaultMinutes)
  const [timestamp, setTimestamp] = useState(Date.now)
  async function act(fn: () => Promise<void>) {
    if (lock.current) return
    lock.current = true
    setBusy(true)
    setError('')
    try {
      await fn()
    } catch (e) {
      setError(String(e))
    } finally {
      lock.current = false
      setBusy(false)
    }
  }
  const post = <T,>(path: string, body?: object) =>
    api<T>(path, {
      method: 'POST',
      body: body ? JSON.stringify(body) : undefined,
    })
  async function open(i: number, id=ids[i], attemptId?:number, checkpoint?:(id:number)=>void) {
    if (!id) return
    const path =
      mode === 'cycle'
        ? '/repetition/cycles/' + contextId + '/items/' + id + '/start'
        : mode === 'session'
          ? '/coach/sessions/' + contextId + '/items/' + id + '/start'
          : '/training/items/' + id + '/start'
    const x = attemptId
      ? await api<Attempt>('/training/items/' + id + '/attempts/' + attemptId)
      : await post<Attempt>(path)
    checkpoint?.(x.id)
    setA(timed && x.status === 'active' && !x.clock
      ? await post<Attempt>('/training/attempts/' + x.id + '/clock', {minutes})
      : x)
    setTimestamp(Date.now())
    setIndex(i)
    setSelected('')
    setHintFrom('')
    setHintTo('')
    setHintText('')
    setCursor(null)
    setSolutionLine(null)
    setPromotions([])
  }
  useEffect(() => {
    if (ids.length) void act(() => open(continuous ? continuous.seen.length - 1 : 0, ids[0], continuous?.attemptId,
      attemptId => {
        if (continuous) continuous.checkpoint?.(continuous.first, picked, attemptId)
      }))
  }, [ids.join(','), mode, contextId])
  async function advance(){
    if(!a||a.status==='active')return
    if(!continuous){
      if(index+1>=total)onDone?.()
      else await open(index+1)
      return
    }
    const next=await continuous.next(picked,a.id)
    if(!next){onDone?.();return}
    const seen=[...picked,next.id]
    await open(index+1,next.id,undefined,attemptId=>continuous.checkpoint?.(next,seen,attemptId))
    setTactic(next)
    setPicked(seen)
  }
  function stop(){
    if(!continuous||!a||a.status!=='active'){onExit?.();return}
    void act(async()=>{
      await post<Attempt>('/training/attempts/'+a.id+'/skip')
      onExit?.()
    })
  }
  function play(uci: string) {
    if (!a || a.status !== 'active' || cursor !== null) return
    void act(async () => {
      const x = await post<Attempt>('/training/attempts/' + a.id + '/answer', {
        uci,
        expected_ply: a.answers.length,
        retry: true,
      })
      setA(x)
      setCursor(null)
      setSelected('')
      setPromotions([])
      setHintFrom('')
      setHintTo('')
      setHintText('')
    })
  }
  function between(from: string, to: string) {
    if (!a || busy || a.status !== 'active' || cursor !== null) return
    const choices = a.legal_moves.filter((m) => m.startsWith(from + to))
    if (choices.length === 1) play(choices[0])
    else if (choices.length > 1) setPromotions(choices)
  }
  function square(s: string) {
    if (!a || busy || a.status !== 'active' || cursor !== null) return
    if (selected && a.legal_moves.some((m) => m.startsWith(selected + s)))
      between(selected, s)
    else {
      const canSelect = a.legal_moves.some((m) => m.startsWith(s))
      if (selected && selected !== s && !canSelect) {
        setError('Lance ilegal. A posição foi preservada.')
        return
      }
      setError('')
      setSelected(canSelect && s !== selected ? s : '')
      setPromotions([])
    }
  }
  const history = a?.history || [],
    prefix = history.length
  const positions =
    solutionLine !== null && a?.solution_positions?.[solutionLine]
      ? [
          ...(a.positions || []).slice(0, prefix),
          ...a.solution_positions[solutionLine],
        ]
      : a?.positions || [a?.fen || '']
  const endStep = positions.length - 1,
    step = Math.min(cursor ?? endStep, endStep),
    fen = positions[step]
  const active = a?.status === 'active',
    canPlay = active && cursor === null && !busy
  useEffect(() => {
    if (!active || !a?.id) return
    const timer = window.setInterval(() => setTimestamp(Date.now()), 250)
    return () => window.clearInterval(timer)
  }, [active, a?.id])
  const remaining = a?.clock ? Date.parse(a.clock.deadline) - timestamp : undefined
  useEffect(() => {
    if (!a || !active || busy || remaining === undefined || remaining > 0 || error) return
    void act(async () => setA(await post<Attempt>('/training/attempts/' + a.id + '/clock/expire')))
  }, [a?.id, active, remaining, busy, error])
  function jump(n: number) {
    if (busy) return
    const next = Math.max(0, Math.min(endStep, n))
    setCursor(next === endStep && solutionLine === null ? null : next)
    setSelected('')
    setPromotions([])
  }
  useEffect(() => {
    const key = (e: KeyboardEvent) => {
      if (
        (e.target as HTMLElement)?.matches(
          'input,textarea,select,[contenteditable=true]',
        ) ||
        !a
      )
        return
      if (['ArrowLeft', 'ArrowRight', 'Home', 'End'].includes(e.key)) {
        e.preventDefault()
        jump(
          e.key === 'Home'
            ? 0
            : e.key === 'End'
              ? endStep
              : step + (e.key === 'ArrowRight' ? 1 : -1),
        )
      }
    }
    window.addEventListener('keydown', key)
    return () => window.removeEventListener('keydown', key)
  }, [step, endStep, busy, a?.id, solutionLine])
  useEffect(() => {
    let cancelled = false
    setEvaluation(undefined)
    setEvalError('')
    if (!a || active || !showBar) return
    const timer = setTimeout(() => {
      void post<Evaluation>('/training/attempts/' + a.id + '/evaluate', {
        step,
        line: solutionLine,
      })
        .then((x) => {
          if (!cancelled) setEvaluation(x)
        })
        .catch((e) => {
          if (!cancelled) setEvalError(String(e))
        })
    }, 350)
    return () => {
      cancelled = true
      clearTimeout(timer)
    }
  }, [a?.id, active, showBar, fen, step, solutionLine])
  if (!a)
    return (
      <div className="panel">
        {error ? <p role="alert">{error}</p> : <p>Preparando posição…</p>}
        <button onClick={stop}>{exitLabel}</button>
      </div>
    )
  const wrong = a.feedback === 'wrong',
    last =
      step === 0
        ? null
        : solutionLine !== null && step > prefix
          ? a.solutions?.[solutionLine]?.[step - prefix - 1]
          : step <= prefix
            ? history[step - 1]?.uci
            : a.answers[step - prefix - 1]
  const from = canPlay ? selected || hintFrom : '',
    targets = canPlay
      ? hintTo
        ? [hintTo]
        : from
          ? a.legal_moves
              .filter((m) => m.startsWith(from))
              .map((m) => m.slice(2, 4))
          : []
      : []
  const moves = a.answer_san || []
  const row = (ply: number) => {
    const n =
      (a.start_move_number || 1) +
      Math.floor((ply + (a.start_turn === 'black' ? 1 : 0)) / 2)
    return n + ((ply + (a.start_turn === 'black' ? 1 : 0)) % 2 ? '…' : '.')
  }
  const score = evaluation?.fen === fen ? evaluation.candidates[0] : undefined,
    scoreTurn = evaluation?.turn
  return (
    <section className={'puzzle-workspace' + (a.item.source==='personal' ? ' personal-puzzle' : '')}>
      <div className="toolbar">
        <button disabled={!!continuous&&busy} onClick={stop}>← {exitLabel}</button>
        <strong>{a.item.source==='personal'?'Desafio da partida':'Exercício'} {index + 1}{!continuous&&' / '+total}</strong>
        {!continuous&&<progress max={total} value={index + 1} />}
        {tactic&&<span>Rating do exercício: {tactic.adaptive.puzzle} · Seu rating de treino {tactic.adaptive.pool==='lichess'?'no acervo Lichess':'no acervo local'}: {tactic.adaptive.rating}{tactic.adaptive.samples<8?' (provisório)':''}</span>}
      </div>
      <div className="toolbar puzzle-clock">
        {a.started_at && <span>Decorrido <time role="timer" aria-label="Tempo decorrido">{clockText(a.elapsed_ms ?? (active ? timestamp - Date.parse(a.started_at) : 0))}</time></span>}
        {a.clock && <span>Restante <time role="timer" aria-label="Tempo restante para o lance">
          {active ? clockText(Math.max(0, (remaining ?? 0) + 999)) : a.clock.expired ? 'Tempo esgotado' : 'Cronômetro encerrado'}
        </time></span>}
        <label>Minutos por lance<input type="number" min={1} max={120} value={minutes} onChange={e => {
          const value = e.target.valueAsNumber
          if (Number.isInteger(value) && value >= 1 && value <= 120) {
            setMinutes(value)
            localStorage.setItem('cb.training.move-minutes', String(value))
          }
        }}/></label>
        <button aria-pressed={timed} disabled={busy} onClick={() => {
          setTimed(!timed)
          localStorage.setItem('cb.training.timed', timed ? '0' : '1')
          if (!timed && active && !a.clock)
            void act(async () => setA(await post<Attempt>('/training/attempts/' + a.id + '/clock', {minutes})))
        }}>{timed ? 'Desativar limite nos próximos exercícios' : 'Ativar limite por lance'}</button>
      </div>
      <div className="puzzle-layout">
        <div className="puzzle-board">
          <div className="analysis-board-row">
            {!active && showBar && (
              <EvaluationBar score={score} perspective={scoreTurn} flipped={a.item.turn === 'black'}/>
            )}
            <Board
              steady
              fen={fen}
              flipped={a.item.turn === 'black'}
              last={last ? [last.slice(0, 2), last.slice(2, 4)] : []}
              onSquare={canPlay ? square : undefined}
              onMove={canPlay ? between : undefined}
              legalMoves={canPlay ? a.legal_moves : []}
              selected={from}
              hintSquare={canPlay ? hintFrom : undefined}
              targets={targets}
            />
          </div>
          {cursor === null && solutionLine === null && a.move_feedback && (
            <p role="status">
              {a.move_feedback.san}:{' '}
              {a.move_feedback.outcome === 'win'
                ? 'Ganha'
                : a.move_feedback.outcome === 'draw'
                  ? 'Empata'
                  : a.move_feedback.outcome === 'loss'
                    ? 'Perde'
                    : 'Resultado exato indisponível'}
            </p>
          )}
          <div
            className="toolbar analysis-navigation"
            aria-label="Navegação dos lances"
          >
            <button
              aria-label="Posição inicial"
              disabled={busy || step === 0}
              onClick={() => jump(0)}
            >
              ⏮
            </button>
            <button
              aria-label="Lance anterior"
              disabled={busy || step === 0}
              onClick={() => jump(step - 1)}
            >
              ‹
            </button>
            <button
              aria-label="Próximo lance"
              disabled={busy || step === endStep}
              onClick={() => jump(step + 1)}
            >
              ›
            </button>
            <button
              aria-label="Posição atual"
              disabled={busy || (cursor === null && solutionLine === null)}
              onClick={() => {
                setSolutionLine(null)
                setCursor(null)
                setSelected('')
              }}
            >
              ⏭
            </button>
          </div>
          {active && cursor !== null && (
            <p role="status">
              Revendo lances. Volte à posição atual para continuar o exercício.
            </p>
          )}
          {!active && (
            <button
              aria-pressed={showBar}
              onClick={() =>
                setShowBar((v) => {
                  localStorage.setItem('ktk.training.bar', v ? '0' : '1')
                  return !v
                })
              }
            >
              Barra de avaliação
            </button>
          )}
          {!active && showBar && evalError && (
            <p role="status">Avaliação indisponível: {evalError}</p>
          )}
          {promotions.map((m) => (
            <button key={m} onClick={() => play(m)}>
              Promover: {m[4]}
            </button>
          ))}
        </div>
        <div className="puzzle-side panel">
          <header>
            <small>
              {a.item.source === 'personal'
                ? 'Minha partida'
                : a.item.source === 'historical' ||
                    a.item.source === 'historical_study'
                  ? 'Partida magistral'
                  : a.item.source === 'endgame'
                    ? 'Treinamento de finais'
                    : a.item.source === 'opening'
                      ? 'Treinamento de aberturas'
                      : a.item.source === 'book'
                        ? 'Livro'
                        : a.item.source}
            </small>
            {a.title && (!hideContext || !active) && <p>{a.title}</p>}
            {a.origin && (
              <p>
                {a.origin.white} × {a.origin.black}
              </p>
            )}
            {a.origin?.year && (
              <p>
                {a.origin.year}
                {a.origin.event ? ' · ' + a.origin.event : ''}
              </p>
            )}
            <h2>
              {active
                ? a.item.turn === 'white'
                  ? '♔ Brancas jogam'
                  : '♚ Pretas jogam'
                : a.feedback === 'invalid'
                  ? 'Posição desconsiderada'
                  : a.status === 'abandoned'
                    ? 'Sessão encerrada'
                    : a.status === 'failed'
                      ? 'Objetivo não alcançado'
                      : a.correct
                        ? '✓ Resolvido sem erros'
                        : '✓ Resolvido após tentativa'}
            </h2>
            {a.item.source === 'personal' && (
              <strong>{personalTactics[a.item.kind === 'refutation' ? 'refutation' : 'correction'].label}</strong>
            )}
            {a.objective && (
              <strong>
                {a.objective === 'win'
                  ? 'Objetivo: vencer'
                  : a.objective === 'draw'
                    ? 'Objetivo: empatar ou vencer'
                    : 'Objetivo: resistir'}
              </strong>
            )}
          </header>
          <div
            className="puzzle-moves"
            aria-label="Lista de lances do exercício"
          >
            {history.length > 0 && (
              <>
                <h3>Lances anteriores</h3>
                {history.map((m, i) => (
                  <button
                    key={'history' + i}
                    disabled={busy}
                    aria-current={step === i + 1 ? 'step' : undefined}
                    onClick={() => jump(i + 1)}
                  >
                    {m.move_number}
                    {m.color === 'white' ? '.' : '…'} {m.san}
                  </button>
                ))}
                <h3>Exercício</h3>
              </>
            )}
            {Array.from(
              {
                length: Math.max(
                  moves.length + 1,
                  ...(a.mistakes || []).map((m) => m.ply + 1),
                ),
              },
              (_, i) => (
                <div key={i} className="puzzle-move-row">
                  <span>{row(i)}</span>
                  <div>
                    {(a.mistakes || [])
                      .filter((m) => m.ply === i)
                      .map((m, j) => (
                        <span key={j} className="puzzle-wrong">
                          ✕ {m.san}{' '}
                        </span>
                      ))}
                    {moves[i] && (
                      <button
                        disabled={busy}
                        aria-current={
                          solutionLine === null && step === prefix + i + 1
                            ? 'step'
                            : undefined
                        }
                        onClick={() => {
                          setSolutionLine(null)
                          setCursor(
                            prefix + i + 1 === a.positions.length - 1
                              ? null
                              : prefix + i + 1,
                          )
                          setSelected('')
                        }}
                        className={
                          i % 2 === 0 && a.item.source !== 'endgame'
                            ? 'puzzle-correct'
                            : ''
                        }
                      >
                        {moves[i]}{' '}
                        {i % 2 === 0 && a.item.source !== 'endgame' ? '✓' : ''}
                      </button>
                    )}
                    {active && i === moves.length && (
                      <span className="puzzle-current">Seu lance</span>
                    )}
                  </div>
                </div>
              ),
            )}
          </div>
          <div
            className={
              'puzzle-feedback ' +
              (wrong
                ? 'puzzle-wrong'
                : a.feedback === 'correct'
                  ? 'puzzle-correct'
                  : '')
            }
            role="status"
          >
            {a.feedback === 'invalid'
              ? a.invalid_reason
              : wrong
                ? '✕ Não é esse lance. Tente novamente.'
                : active
                  ? a.feedback === 'correct'
                    ? a.item.source === 'book' && moves.length > 1
                      ? 'O adversário jogou ' + moves[moves.length - 1] + '. Sua vez.'
                      : '✓ Muito bem. Continue a sequência.'
                    : a.objective
                      ? 'Jogue até alcançar o objetivo.'
                      : 'Encontre o melhor lance.'
                  : a.correct
                    ? '✓ Excelente!'
                    : 'Confira a solução e os lances que tentou.'}
          </div>
          {a.completion_reason && <p role="status">{a.completion_reason}</p>}
          {a.theory && (!hideContext || !active) && <p>{a.theory}</p>}
          {continuous?.checkpoint && a.hints > 0 && <p>Dicas usadas: {a.hints}</p>}
          {hintText && <p>{hintText}</p>}
          {error && <p role="alert">{error}</p>}
          {active ? (
            <div className="toolbar">
              <button
                disabled={busy}
                onClick={() =>
                  void act(async () => {
                    const h = await post<{
                      hint: string
                      hints: number
                      from?: string
                      to?: string
                    }>('/training/attempts/' + a.id + '/hint')
                    setA({...a,hints:h.hints})
                    setHintText(h.hint)
                    setHintFrom(h.from || '')
                    setHintTo(h.to || '')
                  })
                }
              >
                Dica
              </button>
              <button
                disabled={busy}
                onClick={() =>
                  void act(async () => {
                    const x = await post<Attempt>(
                      '/training/attempts/' + a.id + '/skip',
                    )
                    setA(x)
                    setSelected('')
                    setHintFrom('')
                  })
                }
              >
                Pular sem pontuar
              </button>
              <button
                disabled={busy}
                onClick={() =>
                  void act(async () => {
                    const x = await post<Attempt>(
                      '/training/attempts/' + a.id + '/reveal',
                    )
                    setA(x)
                    setHintFrom('')
                    setSelected('')
                    if (x.solution_positions?.length) {
                      setSolutionLine(0)
                      setCursor(prefix)
                    }
                  })
                }
              >
                {a.item.source === 'endgame'
                  ? 'Encerrar posição'
                  : 'Ver solução'}
              </button>
            </div>
          ) : (
            <>
              {!!a.solution_san?.length && <h3>Solução</h3>}
              {a.solution_source === 'engine' && <p>Variante do Stockfish</p>}
              {a.solution_source === 'author' && a.solution_page && a.evidence?.material_id && (
                <p><a href={'/api/books/' + a.evidence.material_id + '/pdf#page=' + a.solution_page}
                      target="_blank" rel="noreferrer">Solução do livro · página {a.solution_page} do PDF</a></p>
              )}
              {a.solution_san?.map((pv, i) => (
                <button
                  key={i}
                  aria-pressed={solutionLine === i}
                  onClick={() => {
                    setSolutionLine(i)
                    setCursor(prefix)
                    setSelected('')
                  }}
                >
                  {pv.join(' ')}
                </button>
              ))}
              <button
                className="puzzle-next"
                disabled={busy}
                onClick={() => void act(advance)}
              >
                {continuous || index + 1 < total
                  ? 'Próximo exercício →'
                  : 'Concluir sessão'}
              </button>
            </>
          )}
          {a.item.game_id && !active && (
            <button
              className="puzzle-game"
              onClick={() =>
                window.open(
                  '?game=' +
                    a.item.game_id +
                    '&ply=' +
                    prefix +
                    '&perspective=' + a.item.turn +
                    '&return_to=' +
                    encodeURIComponent(location.search || '?page=training'),
                  '_blank',
                  'noopener,noreferrer',
                )
              }
            >
              Ver partida de origem ↗
            </button>
          )}
        </div>
      </div>
    </section>
  )
}
