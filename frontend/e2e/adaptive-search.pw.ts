import {expect,test} from '@playwright/test'

test('táticas exige uma origem e permite combinar partidas pessoais e de grandes mestres',async({page},testInfo)=>{
  const requests:string[][]=[]
  await page.route('**/api/training/tactics/next',route=>{
    requests.push(route.request().postDataJSON().sources)
    return route.fulfill({json:null})
  })
  await page.goto('/?page=training')
  const start=page.getByRole('button',{name:'Iniciar sessão',exact:true})
  const personal=page.getByRole('checkbox',{name:'Minhas partidas',exact:true})
  const masters=page.getByRole('checkbox',{name:'Grandes mestres',exact:true})
  await expect(start).toBeDisabled()
  await expect(personal).not.toBeChecked()
  await expect(masters).not.toBeChecked()
  const origins=(await page.getByRole('group',{name:'Origem dos exercícios'}).boundingBox())!
  expect((await start.boundingBox())!.y).toBeGreaterThan(origins.y+origins.height)
  await page.screenshot({path:testInfo.outputPath('taticas-desktop.png'),fullPage:true})
  for(const [option,sources] of [
    [personal,['personal']],
    [masters,['personal','historical']],
    [personal,['historical']],
  ] as const){
    await option.click()
    await expect(start).toBeEnabled()
    await start.click()
    await expect(page.getByRole('status')).toContainText('Nenhuma posição compatível')
    expect(requests.at(-1)).toEqual(sources)
  }
  await masters.uncheck()
  await expect(start).toBeDisabled()
  expect(requests).toHaveLength(3)
  const theme=page.getByLabel('Tema do exercício')
  const difficulty=page.getByLabel('Dificuldade')
  await page.setViewportSize({width:800,height:844})
  expect((await difficulty.boundingBox())!.y).toBe((await theme.boundingBox())!.y)
  await page.setViewportSize({width:390,height:844})
  await personal.check()
  await expect(start).toBeInViewport()
  await expect(start).toBeEnabled()
  const mobileTheme=(await theme.boundingBox())!
  const mobileDifficulty=(await difficulty.boundingBox())!
  expect(mobileDifficulty.width).toBe(mobileTheme.width)
  expect(mobileDifficulty.x).toBe(mobileTheme.x)
})

test('geração e importação de táticas aguardam o início explícito da sessão',async({page})=>{
  let sessionRequests=0
  await page.route('**/api/training/tactics/next',route=>{
    sessionRequests++
    return route.fulfill({json:null})
  })
  await page.route('**/api/training/generate-masters',route=>
    route.fulfill({json:{added:2,games_scanned:5,next_offset:null}}))
  await page.route('**/api/training/generate',route=>
    route.fulfill({json:{added:3,games_scanned:6,next_offset:null}}))
  await page.route('**/api/training/puzzles/import',route=>
    route.fulfill({json:{added:1,invalid:0}}))
  await page.goto('/?page=training')
  await page.getByText('Gerar e importar exercícios',{exact:true}).click()
  await page.getByRole('button',{name:'Gerar das minhas partidas'}).click()
  await expect(page.getByRole('status')).toContainText('3 novos exercícios')
  await page.getByRole('button',{name:'Gerar de grandes mestres'}).click()
  await expect(page.getByRole('status')).toContainText('2 novos exercícios')
  await page.getByLabel('CSV Lichess').setInputFiles({name:'puzzles.csv',mimeType:'text/csv',buffer:Buffer.from('example')})
  await page.getByRole('button',{name:'Importar CSV',exact:true}).click()
  await expect(page.getByRole('status')).toContainText('1 importados')
  await expect(page.getByRole('button',{name:'Iniciar sessão',exact:true})).toBeDisabled()
  expect(sessionRequests).toBe(0)
})

test('o treino de táticas serve uma posição por vez até o usuário encerrar',async({page})=>{
  const selections:{seen:number[],after?:number}[]=[]
  let recorded=false
  await page.route('**/api/training/tactics/next',async route=>{
    const body=route.request().postDataJSON()
    expect(body.difficulty).toBe('hard')
    expect(body.phase_name).toBe('middlegame')
    expect(body.theme).toBe('mate')
    expect(body.sources).toEqual(['lichess'])
    const {seen,after}=body
    if(seen.length)expect(recorded).toBe(true)
    selections.push({seen,after})
    return route.fulfill({json:{id:seen.length?2:1,
      adaptive:{pool:'lichess',puzzle:1500,rating:seen.length?1550:1500,target:1500,samples:seen.length}}})
  })
  const fen='7k/8/8/8/8/8/5Q2/6K1 w - - 0 35'
  const position=(id:number)=>({id,item:{id,fen,turn:'white',source:'lichess',themes:['mate']},fen,
    started_at:'2026-10-01T12:00:00Z',status:'active',correct:null,legal_moves:['f2f8'],answers:[],hints:0,history:[],positions:[fen]})
  await page.route('**/api/training/items/*/start',route=>{
    const id=Number(new URL(route.request().url()).pathname.split('/').at(-2))
    return route.fulfill({json:position(id)})
  })
  await page.route('**/api/training/attempts/1/answer',route=>{
    recorded=true
    return route.fulfill({json:{...position(1),status:'passed',correct:1,answers:['f2f8']}})
  })
  await page.route('**/api/training/attempts/2/skip',route=>route.fulfill({json:{...position(2),status:'abandoned'}}))
  await page.goto('/?page=training&view=middlegame')
  await expect(page.getByLabel('Fase da partida')).toHaveValue('middlegame')
  await expect(page.getByRole('group',{name:'Origem dos exercícios'}).getByRole('checkbox')).toHaveCount(4)
  await expect(page.getByLabel('Tema do exercício').locator('option[value="lucena"], option[value="alekhine_gun"]')).toHaveCount(0)
  await expect(page.getByLabel('Exercícios',{exact:true})).toHaveCount(0)
  await page.getByLabel('Tema do exercício').selectOption('mate')
  await page.getByRole('checkbox',{name:'Lichess',exact:true}).check()
  await page.getByLabel('Dificuldade').selectOption('hard')
  await page.getByRole('button',{name:'Iniciar sessão',exact:true}).click()
  const start=page.getByRole('group',{name:'Tabuleiro '+fen})
  await expect(start).toBeVisible()
  await start.locator('[data-square="f2"]').click()
  await start.locator('[data-square="f8"]').click()
  await expect(page.getByRole('heading',{name:/Resolvido/})).toBeVisible()
  expect(selections).toEqual([{seen:[],after:undefined}])
  await page.getByRole('button',{name:/Próximo exercício/}).click()
  await expect(page.getByText('Exercício 2',{exact:true})).toBeVisible()
  await expect(page.getByText(/rating de treino no acervo Lichess: 1550/)).toBeVisible()
  await expect(page.getByRole('progressbar')).toHaveCount(0)
  expect(selections).toEqual([{seen:[],after:undefined},{seen:[1],after:1}])
  const stopped=page.waitForRequest(request=>request.url().endsWith('/training/attempts/2/skip'))
  await page.getByRole('button',{name:/Encerrar treino/}).click()
  await stopped
  await expect(page.getByRole('heading',{name:'Táticas',exact:true})).toBeVisible()
})

test('os novos temas aparecem no acervo estratégico e nas técnicas de finais',async({page})=>{
  await page.goto('/?page=training&view=themes')
  const acervo=page.getByLabel('Tema da posição')
  await expect(acervo.locator('option[value="alekhine_gun"]')).toHaveText('Canhão de Alekhine')
  await expect(acervo.locator('option[value="positional_exchange_sac"]')).toHaveText('Sacrifício posicional de qualidade')
  await acervo.selectOption('opposition')
  await expect(acervo).toHaveValue('opposition')
  await page.goto('/?page=endgames&view=models&topic=lucena')
  await expect(page.getByLabel('Tema da posição').locator('optgroup[label="Técnicas de finais"] option[value="lucena"]')).toHaveCount(1)
  await expect(page.getByLabel('Tema da posição')).toHaveValue('lucena')
  await page.goto('/?page=endgames&view=models&topic=pin')
  await expect(page.getByRole('heading',{name:'Partidas modelo',exact:true})).toBeVisible()
  await expect(page.getByLabel('Tema da posição')).toHaveValue('pin')
  await expect(page.getByLabel('Fase',{exact:true})).toHaveValue('endgame')
})
