import assert from 'node:assert/strict'
import {execFileSync} from 'node:child_process'
import {fileURLToPath} from 'node:url'
import {Lab} from '../h2/lab.mjs'

const lab = new Lab('H4-repetition','H4','T4 · ciclos da coleção')
const root = fileURLToPath(new URL('../../', import.meta.url))
const button = (name) => lab.page.getByRole('button', {name, exact: typeof name === 'string'})
const go = () => lab.page.goto(lab.origin + '/?page=woodpecker')

async function solve() {
  const response = lab.page.waitForResponse(r => /\/training\/attempts\/\d+\/answer$/.test(r.url()))
  for (const square of ['e2','e4']) {
    await lab.page.locator('.puzzle-board [data-square="' + square + '"]').first().click()
  }
  const result = await response
  assert.ok(result.ok(), await result.text())
  const attempt = await result.json()
  assert.equal(attempt.status, 'passed')
  return attempt.id
}

try {
  await lab.boot(true)
  execFileSync(process.env.H2_PYTHON || 'python', ['-c', `
import chess
from chessbuilder.db import connect
from chessbuilder.training import insert_item
with connect() as c:
    for i in range(2):
        insert_item(c, 'lichess', None, None, None, chess.Board(), 'calculation', ['fork'],
                    [['e2e4']], {}, 1500, 'test-cycle-' + str(i))
`], {cwd:root, env:{...process.env,PYTHONPATH:root,CHESSBUILDER_DATA_DIR:lab.dir+'/db'}})
  await go()
  await button('Criar coleção').click()
  await lab.page.getByLabel('Nome da coleção').fill('Coleção H4')
  await lab.page.getByRole('combobox', {name:/^Ordem/}).selectOption('fixed')
  await button('Selecionar lote (2)').click()
  await button('Salvar coleção (2)').click()
  await button('Iniciar novo ciclo').click()
  const firstAttempt = await solve()
  const [collection] = await lab.request('/repetition/collections')
  const cycles = () => lab.request('/repetition/collections/'+collection.id+'/cycles')
  const [partial] = await cycles()
  assert.equal(collection.order_mode,'fixed')
  assert.deepEqual(partial.items.map(x => x.item_id), collection.item_ids)
  assert.deepEqual(partial.items.map(x => x.attempt_id), [firstAttempt,null])
  assert.equal(partial.metrics.finished,1)

  await lab.restart(true)
  await go()
  await button(/^Coleção H4/).click()
  await lab.page.getByText(/Ciclo 1 · 1\/2 resolvidos/).waitFor()
  await button('Retomar ciclo').click()
  await button('Dica').click()
  await lab.page.getByText('Peça na casa e2', {exact:true}).waitFor()
  const secondAttempt = await solve()
  await button('Concluir sessão').click()
  await lab.page.getByText(/Ciclo 1 · 2\/2 resolvidos · 50.0%/).waitFor()
  const [first] = await cycles()
  assert.ok(first.completed_at)
  assert.deepEqual(first.items.map(x => x.attempt_id), [firstAttempt,secondAttempt])
  assert.equal(first.metrics.unassisted_correct,1)
  assert.ok(first.metrics.elapsed_ms>0)

  await button('Iniciar novo ciclo').click()
  const nextFirst = await solve()
  await button('Próximo exercício →').click()
  const nextSecond = await solve()
  await button('Concluir sessão').click()
  await lab.page.getByText(/Ciclo 2 · 2\/2 resolvidos · 100.0%/).waitFor()
  const [previous, second] = await cycles()
  assert.deepEqual(previous,first)
  assert.ok(second.completed_at)
  assert.equal(second.number,2)
  assert.deepEqual(second.items.map(x => x.item_id),collection.item_ids)
  assert.deepEqual(second.items.map(x => x.attempt_id),[nextFirst,nextSecond])
  assert.equal(new Set([firstAttempt,secondAttempt,nextFirst,nextSecond]).size,4)
  assert.equal(second.metrics.unassisted_correct,2)
  assert.equal(second.metrics.elapsed_ms,second.items.reduce((sum,x)=>sum+x.elapsed_ms,0))
  console.log('T4 passou: retomada 1/2, ordem fixa, 50% e 100% sem dicas, quatro tentativas.')
} finally {
  await lab.stop()
}
