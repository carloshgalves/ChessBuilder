import { Lab, pgn } from './lab.mjs'
import { isDeepStrictEqual } from 'node:util'
import { setTimeout as sleep } from 'node:timers/promises'
import { execFileSync } from 'node:child_process'

const lab = new Lab('H2-P1', 'E1–E6', 'P1')
function check(key, label, expected, observed) {
  const [journey, criterion] = key.split('/')
  const ok = isDeepStrictEqual(expected, observed)
  lab.log('check', { journey, criterion, label, expected, observed, result: ok ? 'pass' : 'fail' })
  console.log(ok ? 'PASS' : 'FAIL', key, label, JSON.stringify(observed))
  if (!ok) process.exitCode = 1
}
const fen = [
  'r1bqkbnr/pppp1ppp/2n5/4p2Q/2B1P3/8/PPPP1PPP/RNB1K1NR b KQkq - 3 3',
  'r1bqkb1r/pppp1ppp/2n2n2/4p2Q/2B1P3/8/PPPP1PPP/RNB1K1NR w KQkq - 4 4',
  'r1bqkb1r/pppp1Qpp/2n2n2/4p3/2B1P3/8/PPPP1PPP/RNB1K1NR b KQkq - 0 4',
]
const button = (name) => lab.page.getByRole('button', { name, exact: true })
const board = () => lab.page.locator('[aria-label^="Tabuleiro "]').first()
const position = async () => (await board().getAttribute('aria-label')).slice(10)
const read = (path) => lab.request(path)
const post = (path, data = {}) => lab.request(path, data)
async function review(mobile, zone) {
  const p = lab.page
  await p.goto(lab.origin + '/?game=1')
  await board().waitFor()
  await p.waitForFunction(() =>
    Array.from(document.images).every((i) => i.complete && i.naturalWidth > 0),
  )
  const { aria } = await lab.capture(zone + ' review')
  check('E2/B1', zone, '01/12/2026', aria.match(/\d{2}\/\d{2}\/2026/)?.[0])
  const boxes = await p
    .locator('[data-square], [aria-label="Lance anterior"], [aria-label="Próximo lance"]')
    .evaluateAll((els) =>
      els.map((e) => {
        const { x, y, width: w, height: h } = e.getBoundingClientRect()
        return {
          id: e.dataset.square || e.ariaLabel,
          x,
          y,
          w,
          h,
          visible:
            x >= 0 &&
            y >= 0 &&
            w > 0 &&
            h > 0 &&
            x + w <= innerWidth &&
            y + h <= innerHeight &&
            e.contains(document.elementFromPoint(x + w / 2, y + h / 2)),
        }
      }),
    )
  lab.log('bounds', { boxes })
  check('E5/R1', 'casas e comandos visíveis ' + zone, 66, boxes.filter((b) => b.visible).length)
  const turn = async (name) => (mobile ? button(name).tap() : button(name).click())
  await turn('3. Qh5')
  check('E5/R2', 'Qh5', fen[0], await position())
  await turn('Girar')
  const flipped = await lab.capture('flip')
  const corner = await board().locator('[data-square]').nth(56).getAttribute('data-square')
  check(
    'E5/R1',
    'perspectiva',
    [fen[0], 'h8', true],
    [
      await position(),
      corner,
      /Teste \(1650\)\s+- text: Brancas[\s\S]*Tabuleiro[\s\S]*Aluno \(1600\)\s+- text: Pretas/.test(
        flipped.aria,
      ),
    ],
  )
  if (mobile) await turn('Próximo lance')
  else {
    await p.locator('h1').click()
    await p.keyboard.press('ArrowRight')
  }
  check('E5/R2', 'Nf6', fen[1], await position())
  await turn('Próximo lance')
  check(
    'E5/R2',
    'mate',
    [fen[2], true],
    [await position(), await button('Próximo lance').isDisabled()],
  )
  await lab.capture('mate')
  await turn('Resumo')
  const report = await lab.capture('ACPL')
  const samples = report.aria.split('\n').filter((l) => l.includes('ACPL'))
  check(
    'E4/M3',
    'denominadores no resumo',
    [true, true],
    [/3\s*\/\s*4/.test(samples[0]), /2\s*\/\s*3/.test(samples[1])],
  )
  lab.log('report', { samples })
  await turn('Modo foco')
  await p
    .getByRole('group', { name: /Tabuleiro/ })
    .first()
    .waitFor()
  await lab.capture('focus')
  check('E5/R1', 'foco mantém posição', fen[2], await position())
  await turn('← Revisão')
  await button('Modo foco').waitFor()
  check(
    'E5/R1',
    'retorno do foco',
    [fen[2], true],
    [await position(), await button('Modo foco').evaluate((el) => el === document.activeElement)],
  )
}
async function history() {
  const p = lab.page
  await p.goto(lab.origin + '/?page=historical&kind=candidates')
  await p.getByRole('button', { name: /1950/ }).first().click()
  const player = p
    .getByRole('row')
    .filter({ hasText: /Bronstein/ })
    .first()
  await player.waitFor()
  await lab.capture('1950')
  const row = await player.innerText()
  lab.log('standings', { row })
  check(
    'E3/F1',
    'Bronstein principal',
    true,
    /\b12\b/.test(row) && /\b18\b/.test(row) && !row.includes('19,5'),
  )
  await button('← Todas as edições').click()
  check(
    'E3/F2',
    'volta à edição',
    true,
    await p.getByRole('button', { name: /1950/ }).first().isVisible(),
  )
}
async function clocks() {
  const tagged = pgn
    .replace('[Event "H0"]', '[Event "Meta"]\n[Opening "Bishop Opening"]\n[ECO "C23"]')
    .replace('e4 e5', 'e4 {[%clk 0:09:59]} e5 {[%clk 0:09:52]}')
  await post('/import/pgn', { pgn: tagged, username: 'Aluno' })
  const id = (await read('/games?source=pgn')).find((g) => g.id !== 1).id
  await lab.page.goto(lab.origin + '/?game=' + id)
  await button('1… e5').click()
  const values = () =>
    lab.page
      .locator('.replay-player-strip')
      .evaluateAll((els) =>
        els.map((e) => [
          e.dataset.color,
          e.querySelector('strong').textContent.trim(),
          e.querySelector('.replay-clock strong').textContent,
        ]),
      )
  const black = ['black', 'Aluno (1600)', '9:52'],
    white = ['white', 'Teste (1650)', '9:59']
  check('E5/R1', 'relógios', [black, white], await values())
  await button('Girar').click()
  check('E5/R1', 'relógios invertidos', [white, black], await values())
  const meta = await lab.capture('clocks')
  check(
    'E5/R1',
    'abertura e ECO',
    [true, true],
    [meta.aria.includes('Bishop Opening'), meta.aria.includes('C23')],
  )
}
async function run() {
  await lab.boot()
  const page = lab.page
  await button('Importar').click()
  await page.getByLabel('Nome do jogador (opcional)').fill('Aluno')
  await page.getByLabel('PGN', { exact: true }).fill(pgn)
  const result = page.waitForResponse((r) => r.url().endsWith('/api/import/pgn'))
  await page.locator('main').getByRole('button', { name: 'Importar', exact: true }).click()
  check('E1/A4', 'importar', 1, (await (await result).json()).added)
  await lab.capture('import')
  const settings = { game_id: 1, level: 'deep', threads: 1, hash_mb: 64, multipv: 2 }
  await post('/analysis/preview', settings)
  check('E4/M1', 'prévia', null, (await read('/games/1')).latest_job)
  for (let i = 0; i < 2; i++) await post('/analysis/queue', settings)
  let game
  const deadline = Date.now() + 150000
  do {
    await sleep(500)
    game = await read('/games/1')
  } while (game.active_job && Date.now() < deadline)
  check(
    'E4/M1',
    'cobertura e unicidade',
    [1, 7, 7],
    [game.available_jobs.length, game.coverage.saved, game.coverage.total],
  )
  check(
    'E4/M2',
    'mate',
    [-1, 'h5f7'],
    [game.moves[5].analysis?.played.mate, game.moves[5].played_line?.[1]?.uci],
  )
  await review(false, 'America/Sao_Paulo')
  const first = await post('/training/generate', { game_ids: [1] })
  const second = await post('/training/generate', { game_ids: [1] })
  const items = await read('/training/items')
  check(
    'E6/T3',
    'repetição e posições',
    [0, true, true],
    [second.added, items.some((i) => i.fen === fen[0]), items.some((i) => i.fen === fen[1])],
  )
  lab.log('generation', { first, second, items })
  const defense = items.find((i) => i.fen === fen[0])
  let attempt
  if (defense) {
    attempt = await post('/training/items/' + defense.id + '/start')
    check('E5/R2', 'prévia sem solução', [fen[0], false], [attempt.fen, 'solutions' in attempt])
    await page.goto(lab.origin + '/?exercise=' + defense.id)
    await board().waitFor()
    const challenge = await lab.capture('defense')
    check('E5/R2', 'resposta oculta', false, /Nf6|Qxf7|g7g6|3… g6/.test(challenge.aria))
    const answer = page.waitForResponse((r) =>
      r.url().endsWith('/attempts/' + attempt.id + '/answer'),
    )
    for (const sq of ['g7', 'g6']) await page.locator('[data-square="' + sq + '"]').click()
    check('E6/T3', 'defesa pela interface', 1, (await (await answer).json()).correct)
    await lab.capture('answered')
  }
  const entry = { name: 'Aberto H0', start_date: '2027-02-01', end_date: '2027-02-03' }
  const tournament = await post('/tournaments', { ...entry, player: 'Aluno' })
  const cal = await post('/my-profile/calendar', {
    ...entry,
    status: 'registered',
    notes: 'levar relógio',
    tournament_id: tournament.id,
  })
  await lab.request(
    '/tournaments/' + tournament.id,
    { ...entry, player: 'Aluno', end_date: '2027-02-04' },
    'PUT',
  )
  for (const source of ['lichess', 'chess.com']) {
    const response = await fetch(lab.origin + '/api/import/sync', {
      method: 'POST',
      headers: { ...lab.headers, 'Content-Type': 'application/json' },
      body: JSON.stringify({ source, username: 'h2missing' }),
    })
    lab.log('sync', { source, status: response.status, error: await response.text() })
  }
  await lab.stop()
  await lab.boot(true, 'UTC')
  const linked = (await read('/my-profile/calendar')).find((r) => r.id === cal.id)
  check(
    'E2/C1',
    'agenda após reinício',
    ['2027-02-04', 'levar relógio'],
    [linked.end_date, linked.notes],
  )
  check('E1/A1', 'após 404 e reinício', [], await read('/accounts'))
  await lab.page.goto(lab.origin + '/?page=import')
  await lab.page.getByLabel('Usuário', { exact: true }).waitFor()
  await lab.page.waitForLoadState('networkidle')
  const reopened = await lab.capture('404')
  check('E1/A1', 'cadastro na tela', false, reopened.aria.includes('h2missing'))
  const again = await read('/games/1')
  check('E4/M1', 'reinício', [game.job?.id, 7], [again.job?.id, again.coverage.saved])
  if (attempt) {
    const saved = await read('/training/attempts/' + attempt.id)
    check('E6/T3', 'defesa reaberta', [attempt.id, 1], [saved.id, saved.correct])
  }
  await review(true, 'UTC')
  if (defense) {
    const start = '/training/items/' + defense.id + '/start'
    const retry = await post(start)
    const base = '/training/attempts/' + retry.id
    await post(base + '/answer', { uci: 'g8f6', expected_ply: 0, retry: true })
    await post(base + '/hint')
    const r = await post(base + '/answer', { uci: 'g7g6', expected_ply: 0, retry: true })
    check('E6/T3', 'erro e ajuda', [0, true], [r.correct, r.hints > 0])
  }
  await lab.stop(true)
  await lab.boot(false, 'America/Sao_Paulo', 3)
  check('E4/M1', 'queda em repouso', 7, (await read('/games/1')).coverage.saved)
  if (defense) {
    const later = await post('/training/items/' + defense.id + '/start')
    const r = await post('/training/attempts/' + later.id + '/answer', {
      uci: 'g7g6',
      expected_ply: 0,
    })
    check(
      'E6/T4',
      'repetição após três dias simulados',
      [true, 1, 0],
      [later.id !== attempt.id, r.correct, r.hints],
    )
  }
  const sql = execFileSync(
    'python',
    [
      '-c',
      `
import sqlite3,json,sys
with sqlite3.connect("file:"+sys.argv[1]+"?mode=ro",uri=True) as c:
 print(json.dumps([c.execute(q).fetchall() for q in ["pragma integrity_check","pragma foreign_key_check","select job_id,ply from move_analysis order by ply"]]))
`,
      lab.dir + '/db/chessbuilder.sqlite3',
    ],
    { encoding: 'utf8' },
  )
  check(
    'E4/M1',
    'SQLite',
    [[['ok']], [], Array.from({ length: 7 }, (_, i) => [game.job?.id, i + 1])],
    JSON.parse(sql),
  )
  await clocks()
  await history()
}
try {
  await run()
} catch (e) {
  lab.log('blocked', { error: e.message })
  if (lab.page) await lab.capture('blocked').catch(() => {})
  console.error(e)
  process.exitCode = 2
} finally {
  await lab.stop()
}
