import {expect,test} from '@playwright/test'

test('a cor com vantagem ocupa a maior parte da barra dos dois lados do tabuleiro', async ({page,request}) => {
  const response = await request.post('/api/import/pgn',{data:{
    pgn:'[White "EvalBarFixture"]\n[Black "Bob"]\n[Result "0-1"]\n\n1. e4 e5 0-1',
  }})
  expect(await response.json()).toMatchObject({added:1})
  const games = await request.get('/api/games?search=EvalBarFixture')
  const [{id}] = await games.json()
  await page.route('**/api/games/'+id,async route => {
    const response = await route.fetch()
    const detail = await response.json()
    const score = {cp:400,mate:null,pv:['e7e5']}
    detail.moves[1].analysis = {perspective:'black',played:score,best:score}
    await route.fulfill({response,json:detail})
  })

  await page.goto('/?game='+id+'&ply=2&perspective=black')
  const bar = page.locator('.analysis-eval')
  await expect(bar).toHaveText('-4.00')
  const fill = bar.locator('div')
  const share = () => fill.evaluate(el => el.getBoundingClientRect().height / el.parentElement!.getBoundingClientRect().height)
  await expect(bar).toHaveCSS('background-color','rgb(41, 43, 46)')
  await expect(fill).toHaveCSS('background-color','rgb(240, 239, 234)')
  await expect.poll(share).toBeLessThan(.5)

  await page.getByRole('button',{name:'Modo análise',exact:true}).click()
  await expect(bar).toHaveText('-4.00')
  await expect(bar).toHaveCSS('background-color','rgb(41, 43, 46)')
  await page.getByRole('button',{name:'Girar',exact:true}).click()
  await expect(bar).toHaveText('-4.00')
  await expect(fill).toHaveCSS('background-color','rgb(41, 43, 46)')
  await expect.poll(share).toBeGreaterThan(.5)
})

test('o diagnóstico abre todos os acertos e falhas do mesmo tema, fase e ritmo', async ({page}) => {
  const practice = {attempts:0,unassisted_correct:0,rate:null}
  const positions = Array.from({length:4},(_,i) => ({
    game_id:i+1,ply:12,move_number:6,san:i===1 ? 'Qxf2#' : 'Qh5',
    opponent:'Jogador '+(i+1),color:'black',failed:i!==1,cp_loss:i===1 ? 0 : 120,
  }))
  await page.route('**/api/coach/report?**',route => {
    expect(new URL(route.request().url()).searchParams.get('include_positions')).toBe('true')
    return route.fulfill({json:{
      coverage:{personal_games:4,analysed_games:4,own_plies:4,analysed_plies:4,witnessed_plies:4},
      competencies:[{theme:'mate',phase:'middlegame',speed:'rapid',opportunities:4,failures:3,
        failure_rate:.75,interval:[.3,.95],confidence:'limited',mean_loss_cp:120,cp_loss_samples:3,examples:[],positions}],
      strengths:[],weaknesses:[],changes:[],transfer:[],phases:[],
      practice:{novel:practice,repeat:practice,retention_3d:practice,unseen_external:practice,elapsed_minutes:0},
    }})
  })
  const fen = 'rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR b KQkq - 0 6'
  await page.route('**/api/explore/position',route => route.fulfill({json:{fen}}))
  await page.goto('/?page=coach')
  await page.getByText('Ver diagnóstico e evolução',{exact:true}).click()
  const row = page.getByRole('row').filter({hasText:'Mate · Meio-jogo · Rápido'})
  await expect(row).toContainText('1 acerto em 4')
  await expect(row).toContainText('25%')
  await expect(row).toContainText('120 cp')
  await row.getByRole('button',{name:'Ver nas suas partidas',exact:true}).click()

  const dialog = page.getByRole('dialog',{name:'Mate · Meio-jogo · Rápido'})
  const list = dialog.getByRole('list',{name:'Posições do recorte'})
  await expect(list.getByRole('button',{name:/Falha/})).toHaveCount(3)
  await expect(list.getByRole('button',{name:/Acerto/})).toHaveCount(1)
  const previewRequest = page.waitForRequest(req => req.url().endsWith('/api/explore/position') && req.postDataJSON().game_id===2)
  await list.getByRole('button',{name:/Acerto/}).click()
  expect((await previewRequest).postDataJSON()).toMatchObject({game_id:2,ply:11})
  await expect(dialog.getByRole('img',{name:'Tabuleiro '+fen})).toBeVisible()
  await expect(dialog.getByRole('heading',{name:'Acerto contra Jogador 2'})).toBeVisible()
  await expect(dialog.getByRole('link',{name:/Rever lance na partida/})).toHaveAttribute('href','?game=2&ply=12&perspective=black')
  await page.setViewportSize({width:390,height:844})
  expect(await dialog.evaluate(el => el.scrollWidth)).toBeLessThanOrEqual(390)
  await page.keyboard.press('Escape')
  await expect(dialog).toHaveCount(0)
})
