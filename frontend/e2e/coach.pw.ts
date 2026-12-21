import {test,expect} from '@playwright/test'
test('coach session and board interaction',async({page,request})=>{
 const csv='PuzzleId,FEN,Moves,Rating,Themes\ncoach-e2e,rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1,e2e4 e7e5,1500,fork\n';
 const imported=await request.post('/api/training/puzzles/import',{data:{csv_text:csv}});
 expect(imported.ok()).toBeTruthy();
 await page.goto('/');
 await page.getByRole('button',{name:'Treinador',exact:true}).click();
 await page.getByLabel('Recorte').selectOption('period');
 await page.getByRole('spinbutton',{name:'Minutos'}).fill('5');
 await page.getByRole('button',{name:'Montar plano'}).click();
 await page.getByRole('button',{name:'Iniciar treino',exact:true}).click();
 await expect(page.locator('button[data-square="e7"]')).toBeVisible();
 await page.getByRole('button',{name:/^e7 /}).click();
 await page.locator('button[data-square="e5"]').click();
 await expect(page.getByRole('heading',{name:/Resolvido sem erros/})).toBeVisible();
 await page.locator('.puzzle-workspace').getByRole('button',{name:'Concluir sessão',exact:true}).click();
 await page.getByRole('button',{name:'Concluir sessão'}).click();
 await expect(page.getByRole('button',{name:'Concluído'})).toBeDisabled();
});

test('retoma o plano salvo e respeita links explícitos para outras sessões', async ({page}) => {
 const items = [201,202].map(item_id => ({item_id,active:1,status:null,correct:null,hints:null}))
 const plan = {
  goal:'defense',minutes:20,allocated:10,unallocated:10,roadmap:[],
  scope:{mode:'latest',limit:20,speed:'rapid',game_ids:[]},
  items:items.map(({item_id}) => ({item_id,minutes:5,reason:'new',themes:['fork']})),
 }
 const session = {id:81,day:'2026-12-21',completed_at:null,completed_items:0,retired_items:0,plan,items}
 const legacy = {...session,id:82,day:'2026-12-20',completed_at:'2026-12-20T00:00:00Z',completed_items:0,
  plan:{allocated:0,unallocated:20,roadmap:[],items:[]},items:[]}
 const fen = 'rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1'
 const attempt = {
  id:301,item:{id:201,fen,turn:'white',source:'lichess',kind:'tactics',themes:['fork']},
  fen,status:'active',legal_moves:['e2e4'],answers:[],answer_san:[],history:[],
  positions:[fen],mistakes:[],hints:0,start_turn:'white',start_move_number:1,
 }
 let solved = false
 let plansCreated = 0
 await page.route('**/api/coach/sessions',route => {
  expect(route.request().postDataJSON()).toMatchObject({goal:'defense'})
  plansCreated++
  return route.fulfill({json:session})
 })
 await page.route('**/api/coach/sessions/81',route => route.fulfill({json:solved
  ? {...session,completed_items:1,items:[{...items[0],status:'passed',correct:1},items[1]]}
  : session
 }))
 await page.route('**/api/coach/sessions/82',route => route.fulfill({json:legacy}))
 await page.route('**/api/coach/sessions/83',route => route.fulfill({status:404,json:{detail:'Sessão não encontrada'}}))
 await page.route('**/api/coach/sessions/81/items/201/start',route => route.fulfill({json:attempt}))
 await page.route('**/api/training/attempts/301/answer',route => {
  expect(route.request().postDataJSON()).toMatchObject({uci:'e2e4'})
  solved = true
  return route.fulfill({json:{...attempt,status:'passed',correct:1}})
 })
 await page.route('**/api/coach/sessions/81/items/202/start',route =>
  route.fulfill({json:{...attempt,id:302,item:{...attempt.item,id:202}}}))

 await page.goto('/?page=coach')
 const objective = page.getByRole('combobox',{name:'Objetivo',exact:true})
 const mount = page.getByRole('button',{name:'Montar plano'})
 const resume = page.getByRole('button',{name:'Retomar treino'})
 const identity = page.locator('#coach-session').getByText(/^Sessão #/)
 await objective.selectOption('defense')
 await mount.click()
 await page.getByRole('button',{name:'Iniciar treino',exact:true}).click()
 await page.locator('button[data-square="e2"]').click()
 await page.locator('button[data-square="e4"]').click()
 await expect(page.getByRole('heading',{name:/Resolvido sem erros/})).toBeVisible()

 await page.reload()
 await expect(identity).toHaveText('Sessão #81 · 21/12/2026 · Defesa')
 await expect(objective).toHaveValue('defense')
 const queue = page.getByRole('region',{name:'Lista de treinamento'})
 await expect(queue.getByText('1/2 concluídos')).toBeVisible()
 await expect(queue.locator('li[aria-current="step"]')).toHaveText(/A seguir/)
 await expect(resume).toBeEnabled()
 await page.getByRole('button',{name:'Ir para o treino em andamento'}).click()
 await expect(resume).toBeFocused()
 const nextAttempt = page.waitForRequest('**/api/coach/sessions/81/items/202/start')
 await resume.click()
 expect((await nextAttempt).method()).toBe('POST')

 await page.getByRole('button',{name:'Táticas',exact:true}).click()
 await page.getByRole('button',{name:'Treinador',exact:true}).click()
 await expect(identity).toHaveText(/Sessão #81.*Defesa/)
 await expect(resume).toBeEnabled()
 await objective.selectOption('conversion')
 await expect(resume).toBeDisabled()
 await expect(page.getByText(/As opções mudaram/)).toBeVisible()
 await page.goBack()
 await page.goBack()
 await expect(identity).toHaveText(/Sessão #81.*Defesa/)
 await expect(resume).toBeEnabled()

 await page.goto('/?coach=82')
 await expect(identity).toHaveText(/Sessão #82.*Objetivo não registrado/)
 await expect(page.getByText('Sessão concluída.')).toBeVisible()
 await page.goto('/?coach=83')
 await expect(page.getByRole('alert').filter({hasText:'Sessão não encontrada'})).toBeVisible()
 await expect(mount).toBeEnabled()
 await page.goto('/?coach=invalido')
 await expect(page.getByRole('alert').filter({hasText:'Identificador de sessão inválido'})).toBeVisible()
 await expect(mount).toBeEnabled()
 await page.goto('/?page=coach')
 await expect(identity).toHaveText(/Sessão #81.*Defesa/)
 await expect(resume).toBeEnabled()
 expect(plansCreated).toBe(1)
})
