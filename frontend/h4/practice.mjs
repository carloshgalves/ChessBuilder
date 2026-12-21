import assert from 'node:assert/strict'
import {execFileSync} from 'node:child_process'
import {fileURLToPath} from 'node:url'
import {contrast} from './contrast.mjs'
import {Lab} from '../h2/lab.mjs'

const lab = new Lab('H4-practice', 'H4', 'T3 · treino pessoal livre')
const root = fileURLToPath(new URL('../../', import.meta.url))
const python = (code) => execFileSync(process.env.H2_PYTHON || 'python', ['-c', code], {
  cwd: root, env: {...process.env, PYTHONPATH: root, CHESSBUILDER_DATA_DIR: lab.dir + '/db'},
  encoding: 'utf8',
})
const button = (name) => lab.page.getByRole('button', {name, exact: true})
const go = () => lab.page.goto(lab.origin + '/?page=training')
async function move(uci) {
  const response = lab.page.waitForResponse(r => /\/training\/attempts\/\d+\/answer$/.test(r.url()))
  for (const square of [uci.slice(0, 2), uci.slice(2, 4)]) {
    await lab.page.locator('.puzzle-board [data-square="' + square + '"]').first().click()
  }
  const result = await response
  assert.ok(result.ok(), await result.text())
  return result.json()
}

try {
  await lab.boot(true)
  python(`
import chess
from chessbuilder.db import connect
from chessbuilder.training import insert_item

with connect() as c:
    for key, kind, theme in [('one', 'defense', 'fork'), ('two', 'defense', 'fork'),
                             ('wrong-objective', 'refutation', 'fork'),
                             ('wrong-theme', 'defense', 'pin')]:
        board = chess.Board()
        if key != 'one':
            board.remove_piece_at({'two': chess.A7, 'wrong-objective': chess.B7, 'wrong-theme': chess.C7}[key])
        insert_item(c, 'personal', None, None, None, board, kind, [theme],
                    [['e2e4', 'e7e5', 'g1f3']], {'mode': 'line', 'played': 'd2d4'},
                    None, key)
    c.execute("UPDATE training_items SET created_at='2026-12-01T12:00:00+00:00'")
`)
  await go()
  await lab.page.getByLabel('Minhas partidas', {exact: true}).check()
  await lab.page.getByLabel('Objetivo nas minhas partidas').selectOption('correction')
  await lab.page.getByLabel('Tema do exercício').selectOption('fork')
  await lab.page.getByLabel('Dificuldade').selectOption('hard')
  await lab.page.getByLabel('Fase da partida').selectOption('opening')
  await lab.page.getByText('Filtrar por data',{exact:true}).click()
  await lab.page.getByLabel('De',{exact:true}).fill('2026-12-01')
  await lab.page.getByLabel('Até',{exact:true}).fill('2026-12-02')
  await button('Iniciar sessão').click()
  await button('Dica').waitFor()
  const wrong = await move('d2d4')
  assert.equal(wrong.feedback, 'wrong')
  await button('Dica').click()
  await lab.page.getByText('Peça na casa e2', {exact: true}).waitFor()
  assert.deepEqual((await contrast(lab.page,'erro e dica no treino pessoal')).violations, [])
  const partial = await move('e2e4')
  assert.deepEqual(partial.answers, ['e2e4', 'e7e5'])
  assert.equal(partial.hints, 1)

  async function resume(expected) {
    const read = lab.page.waitForResponse(r => r.url().endsWith('/items/' + expected.item.id + '/attempts/' + expected.id))
    await button('Retomar treino').focus()
    const colors = await contrast(lab.page,'retomada do treino pessoal')
    assert.deepEqual(colors.violations, [])
    await button('Retomar treino').click()
    const result = await read
    assert.ok(result.ok(), await result.text())
    const restored = await result.json()
    for (const key of ['id', 'item', 'fen', 'answers', 'mistakes', 'hints', 'started_at', 'status']) {
      assert.deepEqual(restored[key], expected[key], key)
    }
    await lab.page.getByText('Corrigir meu erro', {exact: true}).waitFor()
    await lab.page.getByText('Dicas usadas: 1', {exact: true}).waitFor()
    await lab.page.getByText('✕ d4', {exact: true}).waitFor()
  }
  await lab.page.reload()
  await resume(partial)
  await lab.restart(true)
  await go()
  await resume(partial)

  const completed = await move('g1f3')
  assert.equal(completed.id, partial.id)
  assert.equal(completed.status, 'passed')
  assert.equal(completed.correct, 0)
  await lab.page.reload()
  await resume(completed)
  const request = lab.page.waitForRequest(r => r.url().endsWith('/tactics/next'))
  const start = lab.page.waitForResponse(r => /\/training\/items\/\d+\/start$/.test(r.url()))
  await button('Próximo exercício →').click()
  assert.deepEqual((await request).postDataJSON(), {
    sources: ['personal'], personal_objective: 'correction', theme: 'fork',
    phase_name: 'opening', difficulty: 'hard', start: '2026-12-01', end: '2026-12-02',
    seen: [partial.item.id], after: partial.id,
  })
  const next = await (await start).json()
  assert.notEqual(next.item.id, partial.item.id)
  assert.equal(next.item.kind, 'defense')
  assert.deepEqual(next.item.themes, ['fork'])
  await lab.page.getByText('Desafio da partida 2', {exact: true}).waitFor()
  await lab.page.reload()
  await button('Retomar treino').click()
  await lab.page.getByText('Desafio da partida 2', {exact: true}).waitFor()

  assert.equal(python(`
from chessbuilder.db import connect
with connect() as c:
    print(c.execute('SELECT COUNT(*) FROM training_attempts').fetchone()[0])
`).trim(), '2')
  console.log('T3 passou: erro, dica, progresso, reinício, conclusão, avanço filtrado e duas tentativas.')

} finally {
  await lab.stop()
}
