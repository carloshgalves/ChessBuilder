import {describe, expect, it} from 'vitest'
import {syncFeedback} from './Import'
import {positionLabel, type PositionStatus} from './positionStatus'
import {cycleDuration} from './Woodpecker'

describe('estado da posição atual', () => {
  it('prioriza mate sobre xeque e volta à vez ao recuar', () => {
    const before: PositionStatus = {turn: 'white', check: false, result: null, termination: null}
    expect(positionLabel({...before, turn: 'black', check: true})).toBe('Pretas jogam · Xeque')
    expect(positionLabel({turn: 'black', check: true, result: '1-0', termination: 'CHECKMATE'}))
      .toBe('Xeque-mate · Brancas vencem')
    expect(positionLabel(before)).toBe('Brancas jogam')
  })

  it.each([
    ['STALEMATE', 'afogamento'],
    ['INSUFFICIENT_MATERIAL', 'material insuficiente'],
    ['SEVENTYFIVE_MOVES', 'regra dos 75 lances'],
    ['FIVEFOLD_REPETITION', 'repetição quíntupla'],
  ])('identifica empate automático por %s', (termination, reason) => {
    expect(positionLabel({turn: 'black', check: false, result: '1/2-1/2', termination}))
      .toBe('Empate por ' + reason)
  })
})

it.each([[0, '0 s'], [1, '< 1 s'], [8000, '8 s'], [13000, '13 s'], [59000, '59 s'], [60000, '1 min'], [61000, '1 min 1 s']])(
  'formata a duração de %d ms',
  (milliseconds, label) => expect(cycleDuration(milliseconds)).toBe(label),
)

it('reserva a mensagem de sucesso sem partidas novas para a sincronização sem falhas', () => {
  const empty = {added: 0, skipped: 0, excluded: 0, errors: []}
  expect(syncFeedback('/import/sync', empty)).toContain('Nenhuma partida nova para importar')
  expect(syncFeedback('/import/sync', {...empty, skipped: 2, excluded: 1})).toContain('Use Atualizar')
  expect(syncFeedback('/import/sync', {...empty, errors: [{error: 'Falha de consulta'}]})).toBeNull()
  expect(syncFeedback('/import/sync', {...empty, added: 1})).toBeNull()
  expect(syncFeedback('/import/pgn', empty)).toBeNull()
})
