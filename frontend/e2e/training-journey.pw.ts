import {test,expect} from '@playwright/test'

test('objetivo, treinador, finais e retorno ao contexto',async({page,request},testInfo)=>{
 const errors:string[]=[]
 page.on('pageerror',e=>errors.push(e.message))
 const name='Meta QA rapid '+Date.now()
 const goal=await request.post('/api/goals',{data:{name,system:'chess.com',category:'rapid',target:1900,baseline:1600,current:1700}})
 expect(goal.ok()).toBeTruthy()
 await page.goto('/?page=goals')
 await expect(page.getByRole('heading',{name:'Objetivos de treino'})).toBeVisible()
 await expect(page.getByText(name)).toBeVisible()
 await expect(page.getByRole('button',{name:'Criar meta'})).toHaveCSS('background-color','rgb(82, 125, 63)')
 await page.screenshot({path:testInfo.outputPath('objetivos-desktop.png'),fullPage:true})
 await page.getByRole('button',{name:'Treinador',exact:true}).click()
 await page.getByLabel('Meta de rating (opcional)').selectOption({label:name+' · 1900 chess.com · rapid'})
 await expect(page.getByLabel('Ritmo')).toHaveValue('rapid')
 await expect(page.getByText('Para metas de jogo, o ritmo')).toBeVisible()
 await page.getByRole('button',{name:'Finais',exact:true}).click()
 await page.getByRole('button',{name:/Xeque-mates/}).click()
 await page.getByRole('button',{name:/Mate de dama/}).click()
 await page.getByLabel('Posições por série').selectOption('1')
 await page.getByRole('button',{name:'Iniciar treinamento'}).click()
 await expect(page.locator('.puzzle-workspace')).toBeVisible()
 await page.locator('.puzzle-workspace').getByRole('button',{name:'← Finais'}).click()
 await expect(page.getByRole('heading',{name:'Treinamento de finais'})).toBeVisible()
 await expect(page.getByRole('button',{name:/Mate de dama/})).toHaveAttribute('aria-pressed','true')
 const checkboxLayout=await page.locator('.checkbox-option').evaluate(el=>{const input=el.querySelector('input')!.getBoundingClientRect(),label=el.getBoundingClientRect();return {inputX:input.x,labelX:label.x,height:label.height}})
 expect(checkboxLayout.inputX-checkboxLayout.labelX).toBeLessThan(5)
 expect(checkboxLayout.height).toBeLessThan(45)
 await page.screenshot({path:testInfo.outputPath('finais-desktop.png'),fullPage:true})
 await page.getByRole('button',{name:'Repetição',exact:true}).click()
 await expect(page.getByRole('heading',{name:'Revisar erros recentes'})).toBeVisible()
 await page.getByLabel('Últimas partidas').selectOption('50')
 await expect(page.getByLabel('Últimas partidas')).toHaveValue('50')
 await page.getByLabel('Ritmo').selectOption('bullet')
 await page.getByRole('button',{name:'Criar coleção das partidas recentes'}).click()
 await expect(page.getByRole('alert')).toContainText('Nenhuma partida pessoal encontrada')
 expect(errors).toEqual([])
})

test('mudança de critérios invalida o plano até ele ser remontado',async({page})=>{
 await page.route('**/api/coach/sessions',async route=>{
  if(route.request().method()!=='POST')return route.continue()
  await route.fulfill({json:{id:999,completed_at:null,completed_items:0,retired_items:0,plan:{allocated:3,unallocated:17,items:[{item_id:12,minutes:3,reason:'new_practice',themes:['fork']}],roadmap:[]},items:[{item_id:12,status:null,active:1,correct:null,hints:null}]}})
 })
 await page.goto('/?page=coach')
 await page.getByRole('button',{name:'Montar plano'}).click()
 const start=page.getByRole('button',{name:'Iniciar treino',exact:true})
 await expect(start).toBeEnabled()
 await page.getByLabel('Minutos').fill('30')
 await expect(page.getByText('As opções mudaram.')).toBeVisible()
 await expect(start).toBeDisabled()
 await page.getByRole('button',{name:'Montar plano'}).click()
 await expect(start).toBeEnabled()
})

test('treino em tela estreita mantém navegação e conteúdo visíveis',async({page},testInfo)=>{
 await page.setViewportSize({width:390,height:844})
 await page.goto('/?page=endgames')
 await expect(page.getByRole('heading',{name:'Treinamento de finais'})).toBeVisible()
 await page.getByRole('button',{name:'☰ Menu'}).click()
 await page.getByRole('button',{name:'Objetivos',exact:true}).click()
 await expect(page.getByRole('heading',{name:'Objetivos de treino'})).toBeVisible()
 const overflow=await page.evaluate(()=>document.documentElement.scrollWidth>window.innerWidth+1)
 expect(overflow).toBe(false)
 await page.screenshot({path:testInfo.outputPath('objetivos-mobile.png'),fullPage:true})
})

test('meta vinculada ao torneio pode ser criada e revisitada',async({page,request})=>{
 const name='Meta FIDE QA '+Date.now()
 const response=await request.post('/api/tournaments',{data:{name:'Open QA',player:'Jogador QA',start_date:'2030-01-01',end_date:'2030-01-02',minutes:15,increment:10,rounds:7}})
 expect(response.ok()).toBeTruthy()
 const tournament=await response.json()
 await page.goto('/?page=tournaments&tournament='+tournament.id)
 await page.getByRole('link',{name:'Definir ou atualizar objetivo →'}).click()
 await page.getByLabel('Nome da meta').fill(name)
 await page.getByLabel('Sistema').selectOption('fide')
 await page.getByLabel('Modalidade').selectOption('classical')
 await page.getByLabel('Rating desejado').fill('1800')
 await expect(page.getByLabel('Torneio vinculado (opcional)')).toHaveValue(String(tournament.id))
 await page.getByRole('button',{name:'Criar meta'}).click()
 await expect(page.getByText(name)).toBeVisible()
 await page.reload()
 await expect(page.getByText(name)).toBeVisible()
 await page.getByRole('link',{name:'← Voltar ao torneio'}).click()
 await expect(page.getByText(name)).toBeVisible()
})

test('revisão de partida retorna à origem sem redirecionamento externo',async({page,request})=>{
 const imported=await request.post('/api/import/pgn',{data:{username:'QA Journey',pgn:'[White "QA Journey"]\n[Black "QA Opponent"]\n[Result "*"]\n\n1. e4 e5 *'}})
 expect(imported.ok()).toBeTruthy()
 const games=await (await request.get('/api/games?search=QA%20Journey')).json()
 await page.goto('/?game='+games[0].id+'&return_to='+encodeURIComponent('?page=endgames'))
 await page.getByRole('button',{name:'← Finais'}).click()
 await expect(page.getByRole('heading',{name:'Treinamento de finais'})).toBeVisible()
 await page.goto('/?game='+games[0].id+'&return_to='+encodeURIComponent('https://example.org'))
 await page.getByRole('button',{name:'← Partidas'}).click()
 await expect(page.getByRole('heading',{name:'Partidas',exact:true})).toBeVisible()
})

test('áreas de treino cabem no celular e apresentam controles acessíveis',async({page},testInfo)=>{
 await page.setViewportSize({width:390,height:844})
 for(const [key,heading] of [['training','Táticas'],['coach','Treinador diário'],['endgames','Treinamento de finais'],['repertoire','Repertório de aberturas'],['woodpecker','Repetição e revisão espaçada']]){
  await page.goto('/?page='+key)
  await expect(page.getByRole('heading',{name:heading,exact:true})).toBeVisible()
  if(key==='repertoire')await expect(page.getByRole('heading',{name:'Variantes principais'})).toBeVisible()
  await expect.poll(()=>page.evaluate(()=>document.documentElement.scrollWidth-window.innerWidth)).toBeLessThanOrEqual(1)
  await page.screenshot({path:testInfo.outputPath(key+'-mobile.png'),fullPage:true})
 }
})

test('treino de abertura retorna ao catálogo selecionado',async({page})=>{
 await page.goto('/?page=repertoire')
 await expect(page.getByRole('heading',{name:'Variantes principais'})).toBeVisible()
 await page.getByRole('button',{name:'Treinar no tabuleiro'}).click()
 await expect(page.locator('.puzzle-workspace')).toBeVisible()
 await page.locator('.puzzle-workspace').getByRole('button',{name:'← Voltar'}).click()
 await expect(page.getByRole('heading',{name:'Catálogo de aberturas'})).toBeVisible()
 await expect(page.getByLabel('Abertura / defesa')).toHaveValue('caro-kann')
})


test('Objetivos atualiza rating, barra de progresso e conquista na aba aberta',async({page})=>{
 let rating=1804
 let revision=0
 await page.clock.install()
 await page.route('**/api/dashboard/revision',route=>route.fulfill({json:{revision}}))
 await page.route('**/api/goals',route=>route.fulfill({json:[{
  id:1,name:'Rápido 1820',system:'chess.com',category:'rapid',target:1820,baseline:1804,
  current:rating,manual_current:1804,deadline:null,tournament_id:null,account_id:1,linked_account_id:1,
  account_username:'alice',rating_source:'platform',progress:Math.min(1,(rating-1804)/16),achieved:rating>=1820,
 }]}))
 await page.goto('/?page=goals')
 const card=page.getByRole('article').filter({hasText:'Rápido 1820'})
 const progress=card.getByRole('progressbar')
 await expect(card).toContainText('1804 / 1820')
 await expect(progress).toHaveJSProperty('value',0)
 rating=1814;revision++
 await page.clock.fastForward(15_000)
 await expect(card).toContainText('1814 / 1820')
 await expect(progress).toHaveJSProperty('value',0.625)
 rating=1822;revision++
 await page.clock.fastForward(15_000)
 await expect(card).toContainText('Conquistada')
 await expect(progress).toHaveJSProperty('value',1)
})
