import {expect,test} from '@playwright/test'

test('a visão geral atualiza após uma importação sem recarregar a página', async ({page,request})=>{
 const base='/?page=dashboard'
 await page.clock.install()
 await page.goto(base)
 await page.getByText('Filtrar resultados',{exact:true}).click()
 await page.getByLabel('De',{exact:true}).fill('2024-06-12')
 await page.getByLabel('Até',{exact:true}).fill('2024-06-12')
 const total=page.locator('.stat').filter({hasText:'Partidas do perfil'}).locator('strong')
 await expect(total).toHaveText('0')
 await page.getByRole('button',{name:'Calcular relatório'}).click()
 const timing=page.locator('.time-management')
 await expect(timing).toContainText('0 de 0 partidas')

 const headers='[White "DashboardRefresh"]\n[Black "Bob"]\n[Date "2024.06.12"]\n[Result "1-0"]\n\n'
 const moves='1. e4 e5 2. Nf3 Nc6 3. Bb5 a6 4. Ba4 Nf6 5. O-O Be7'
 const pgn=headers+moves+' 1-0\n\n'+headers+moves+' 6. Re1 1-0'
 const response=await request.post('/api/import/pgn',{data:{pgn,username:'DashboardRefresh'}})
 expect(await response.json()).toMatchObject({added:2})

 await page.clock.runFor(15_000)
 await expect(total).toHaveText('1')
 await expect(timing).toContainText('1 de 1 partidas')
 await expect(page).toHaveURL(base)
})

test('as estatísticas da conta atualizam ao voltar à aba', async ({page})=>{
 let games=0
 await page.route('**/api/dashboard/revision',route=>route.fulfill({json:{revision:games}}))
 await page.route('**/api/my-profile',route=>route.fulfill({json:{
  name:'Meu perfil',events:[],lichess:[],
  fide:{external_id:null,ratings:null,results:[]},cbx:{external_id:null,ratings:null,results:[]},
  'chess.com':[{id:1,username:'DashboardRefresh',modes:{rapid:{games,wins:games,draws:0,losses:0,last_rating:1600}}}],
 }}))
 await page.goto('/?page=profile')
 await expect(page.getByRole('heading',{name:'Identificação FIDE'})).toBeVisible()
 games=1
 await page.getByRole('button',{name:'Chess.com',exact:true}).click()
 const rapid=page.getByRole('row').filter({hasText:'Rápido'})
 await expect(rapid.getByRole('cell').nth(2)).toHaveText('1')

 games=2
 await page.evaluate(()=>document.dispatchEvent(new Event('visibilitychange')))
 await expect(rapid.getByRole('cell').nth(2)).toHaveText('2')
})

test('os cards preservam o recorte e permitem rever uma partida e voltar',async({page,request},info)=>{
 const pgn='[White "Visão QA"]\n[Black "Rival QA"]\n[Date "2025.03.18"]\n[WhiteElo "1600"]\n[TimeControl "900+10"]\n[Result "1-0"]\n\n1. e4 e5 2. Nf3 Nc6 3. Bb5 a6 4. Ba4 Nf6 5. O-O Be7 6. Re1 1-0'
 const response=await request.post('/api/import/pgn',{data:{pgn,username:'Visão QA'}})
 expect(await response.json()).toMatchObject({added:1})
 const real=await (await request.get('/api/dashboard?start=2025-03-18&end=2025-03-18&speed=rapid')).json()
 const game=real.opponents.find((row:{name:string})=>row.name==='Rival QA')
 const points=[1482,1510,1505,1489,1527,1550,1541,1568,1580,1564,1542,1560,1599,1581,1621,1600,1635].map((rating,i)=>({
  date:'2025-03-'+String(i+1).padStart(2,'0'),rating,game_id:game.game_id,
 }))
 const rapid={...real.ratings[0],source:'lichess',points,peak:points.at(-1),delta:153,drawdown:{points:38}}
 const blitz={...rapid,source:'chess.com',speed:'blitz',points:points.slice(0,1),peak:points[0],delta:0,drawdown:{points:0}}
 await page.route('**/api/dashboard?**',route=>{
  const speed=new URL(route.request().url()).searchParams.get('speed')
  return route.fulfill({json:{...real,previous:undefined,ratings:speed?[rapid]:[rapid,blitz],personal_games:289,total:314,
   outcomes:{win:159,draw:28,loss:102},completed_personal_games:289,analysed_plies:5604,
   streaks:{win:7,loss:4},mates:{delivered:74,received:46},accuracy:{all:83.6,white:84,black:83.2}}})
 })
 await page.route('**/api/auto-sync',route=>route.fulfill({json:{enabled:true,accounts:[{status:'idle'}],total_added:0}}))
 await page.setViewportSize({width:1440,height:970})
 await page.goto('/?page=dashboard')
 const chart=page.getByRole('slider',{name:'Histórico de rating'})
 await expect(chart).toHaveAttribute('aria-valuenow','17')
 await page.screenshot({path:info.outputPath('desktop.png')})
 await chart.press('ArrowLeft')
 await expect(chart).toHaveAttribute('aria-valuetext',/1600 pontos/)
 const stream=page.getByLabel('Histórico por conta e ritmo')
 await stream.selectOption({index:1})
 await expect(chart).toHaveAttribute('aria-valuetext',/1482 pontos/)
 await page.getByLabel('Ritmo',{exact:true}).selectOption('rapid')
 await expect(stream.locator('option')).toHaveCount(1)
 await page.setViewportSize({width:390,height:844})
 await page.screenshot({path:info.outputPath('mobile.png'),fullPage:true})
 for(const [name,heading] of [['Partidas do perfil','Atividade'],['Precisão','Qualidade dos lances'],['Vitórias','Resultados por grupo']]){
  const card=page.getByRole('group',{name:'Gráficos de desempenho'}).getByRole('button',{name:new RegExp(name)})
  await card.click()
  await expect(card).toHaveAttribute('aria-pressed','true')
  await expect(page.getByRole('heading',{name:heading,exact:true})).toBeVisible()
  expect(await page.evaluate(()=>document.documentElement.scrollWidth)).toBeLessThanOrEqual(390)
 }
 await page.getByLabel('Agrupar resultados').selectOption('opponents')
 await page.getByRole('link',{name:/Desempenho de treino/}).click()
 await page.getByRole('link',{name:/Minhas partidas/}).click()
 await expect(page.getByLabel('Agrupar resultados')).toHaveValue('opponents')
 await page.getByRole('link',{name:/Rival QA/}).first().click()
 await expect(page.getByRole('heading',{name:'Visão QA × Rival QA'})).toBeVisible()
 await page.getByRole('button',{name:'← Visão geral'}).click()
 await expect(page.getByLabel('Ritmo',{exact:true})).toHaveValue('rapid')
 await expect(page.getByLabel('Agrupar resultados')).toHaveValue('opponents')
})

test('uma falha permite tentar novamente sem exibir o diagnóstico interno',async({page},info)=>{
 await page.route('**/api/dashboard/revision',route=>route.fulfill({status:500,json:{detail:'Traceback: /tmp/PRIVATE'}}),{times:1})
 await page.goto('/?page=dashboard&start=2090-01-01')
 await expect(page.getByRole('alert')).not.toContainText(/PRIVATE|Traceback|Error:/)
 await page.getByRole('button',{name:'Tentar novamente'}).click()
 await expect(page.getByRole('heading',{name:'Nenhuma partida encontrada'})).toBeVisible()
 await page.screenshot({path:info.outputPath('empty.png')})
 await page.route('**/api/auto-sync',route=>route.fulfill({json:{enabled:true,accounts:[{id:8,source:'lichess',username:'Alice',total_added:3,status:'error',error:'PRIVATE'}]}}))
 await page.route('**/api/import/pgn',route=>route.fulfill({json:{added:0,skipped:0,errors:[{error:'PRIVATE'}]}}))
 await page.goto('/?page=import')
 await expect(page.getByText(/Nova tentativa programada/)).toBeVisible()
 await page.getByLabel('PGN',{exact:true}).fill('x')
 await page.getByRole('main').getByRole('button',{name:'Importar',exact:true}).click()
 await expect(page.getByText(/registros ficaram pendentes/)).toBeVisible()
 await expect(page.locator('body')).not.toContainText(/PRIVATE|backend|Traceback/)
})
