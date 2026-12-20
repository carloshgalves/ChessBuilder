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
 const pgn=headers.replace('1-0','0-1')+moves+' 0-1\n\n'+headers+moves+' 6. Re1 1-0'
 const response=await request.post('/api/import/pgn',{data:{pgn,username:'DashboardRefresh'}})
 expect(await response.json()).toMatchObject({added:2})

 await page.clock.runFor(15_000)
 await expect(total).toHaveText('1')
 await expect(timing).toContainText('1 de 1 partidas')
 await expect(page.locator('.stat').filter({hasText:'Partidas no recorte'}).locator('strong')).toHaveText('1')
 await expect(page.locator('.stat').filter({hasText:'Vitórias'}).locator('strong')).toHaveText('1')
 await expect(page.locator('.stat').filter({hasText:'Derrotas'}).locator('strong')).toHaveText('0')
 await expect(page.getByText(/pelo menos 11 meios-lances/)).toBeVisible()
 const library=await (await request.get('/api/games?search=DashboardRefresh')).json()
 expect(library.map((game:{result:string})=>game.result).sort()).toEqual(['0-1','1-0'])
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
 await expect(rapid.getByRole('cell').nth(2)).toHaveAccessibleName('1')

 games=2
 await page.evaluate(()=>document.dispatchEvent(new Event('visibilitychange')))
 await expect(rapid.getByRole('cell').nth(2)).toHaveAccessibleName('2')
})
