import {expect,test} from '@playwright/test'

test('táticas exige uma origem e permite combinar partidas pessoais e de grandes mestres',async({page},testInfo)=>{
  const requests:{sources:string[],personal_objective?:string}[]=[]
  await page.route('**/api/training/tactics/next',route=>{
    requests.push(route.request().postDataJSON())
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
  const objective=page.getByLabel('Objetivo nas minhas partidas')
  const submit=async()=>{
    await expect(start).toBeEnabled()
    await start.click()
    await expect(page.getByRole('status')).toContainText('Nenhuma posição compatível')
  }
  await expect(objective).toHaveCount(0)
  await personal.check()
  await expect(objective).toHaveValue('correction')
  await expect(objective).toHaveAccessibleDescription(/antes do erro, pelo seu lado/)
  await submit()
  await masters.check()
  await objective.selectOption('refutation')
  await expect(objective).toHaveAccessibleDescription(/depois do erro, pelo lado do adversário.*somente às suas partidas/)
  await submit()
  await personal.uncheck()
  await expect(objective).toHaveCount(0)
  await submit()
  expect(requests.map(({sources,personal_objective})=>[sources,personal_objective])).toEqual([
    [['personal'],'correction'],
    [['personal','historical'],'refutation'],
    [['historical'],undefined],
  ])
  await masters.uncheck()
  await expect(start).toBeDisabled()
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

test('o objetivo pessoal e a cor correspondem à posição, inclusive ao avançar com origens mistas',async({page})=>{
  const before='r1bqkbnr/pppp1ppp/2n5/4p2Q/2B1P3/8/PPPP1PPP/RNB1K1NR b KQkq - 3 3'
  const after='r1bqkb1r/pppp1ppp/2n2n2/4p2Q/2B1P3/8/PPPP1PPP/RNB1K1NR w KQkq - 4 4'
  const positions=[
    {id:1,fen:before,source:'personal',kind:'defense',turn:'black'},
    {id:2,fen:after,source:'personal',kind:'refutation',turn:'white'},
    {id:3,fen:before,source:'historical',kind:'historical_tactics',turn:'black'},
  ]
  const attempt=(id:number)=>{
    const item=positions[id-1]
    return {id,item,fen:item.fen,positions:[item.fen],history:[],answers:[],answer_san:[],
      hints:0,status:'active',correct:null,legal_moves:id===2?['h5f7']:['g7g6']}
  }
  await page.route('**/api/training/tactics/next',route=>{
    const query=route.request().postDataJSON()
    if(query.personal_objective==='refutation'){
      expect(query.sources).toEqual(['personal','historical'])
    }
    if(query.seen.length){
      expect(query).toMatchObject({personal_objective:'refutation',sources:['personal','historical'],seen:[2],after:2})
    }
    return route.fulfill({json:{id:query.seen.length?3:query.personal_objective==='refutation'?2:1,
      adaptive:{pool:'local',puzzle:1500,rating:1500,target:1500,samples:0}}})
  })
  await page.route('**/api/training/items/*/start',route=>{
    const id=Number(new URL(route.request().url()).pathname.split('/').at(-2))
    return route.fulfill({json:attempt(id)})
  })
  await page.route('**/api/training/attempts/1/skip',route=>route.fulfill({json:{...attempt(1),status:'abandoned'}}))
  await page.route('**/api/training/attempts/2/answer',route=>route.fulfill({json:{...attempt(2),status:'passed',correct:1}}))
  await page.goto('/?page=training')
  await page.getByLabel('Minhas partidas',{exact:true}).check()
  const start=page.getByRole('button',{name:'Iniciar sessão',exact:true})
  const side=page.locator('.puzzle-side')
  await start.click()
  await expect(side.getByRole('heading',{name:/Pretas jogam/})).toBeVisible()
  await expect(side.getByText('Corrigir meu erro')).toBeVisible()
  await expect(side).not.toContainText('g6')
  await page.getByRole('button',{name:/Encerrar treino/}).click()
  await page.getByLabel('Objetivo nas minhas partidas').selectOption('refutation')
  await page.getByLabel('Grandes mestres',{exact:true}).check()
  await start.click()
  await expect(side.getByRole('heading',{name:/Brancas jogam/})).toBeVisible()
  await expect(side.getByText('Entender a refutação')).toBeVisible()
  await expect(side).not.toContainText('Qxf7#')
  const board=page.getByRole('group',{name:'Tabuleiro '+after})
  await board.locator('[data-square="h5"]').click()
  await board.locator('[data-square="f7"]').click()
  await page.getByRole('button',{name:/Próximo exercício/}).click()
  await expect(side.getByText('Partida magistral')).toBeVisible()
  await expect(side.getByText('Entender a refutação')).toHaveCount(0)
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
