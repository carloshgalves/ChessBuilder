import {expect,test} from '@playwright/test'

test.use({viewport:{width:390,height:844},hasTouch:true,isMobile:true})

test('recovers an imported game for personal practice without duplicating it', async ({page,request},info) => {
 const pgn='[White "Visitante H4"]\n[Black "Aluno H4 Pessoal"]\n[Result "1-0"]\n[TimeControl "600+5"]\n\n1. e4 e5 2. Bc4 Nc6 3. Qh5 Nf6 4. Qxf7# 1-0'
 const query='/api/games?search=Aluno+H4+Pessoal'
 const importResult=await request.post('/api/import/pgn',{data:{pgn}})
 expect((await importResult.json()).added).toBe(1)
 const original=await (await request.get(query)).json()
 expect(original).toHaveLength(1)
 expect(original[0].player_color).toBeNull()

 await page.goto('/?page=training')
 await page.getByLabel('Minhas partidas',{exact:true}).check()
 await page.getByRole('button',{name:'Iniciar sessão'}).tap()
 const importLink=page.getByRole('link',{name:'importe o PGN com seu nome'})
 await expect(importLink).toBeVisible()
 await page.screenshot({path:info.outputPath('treino-pessoal-vazio.png'),fullPage:true})
 await importLink.tap()
 const player=page.getByRole('textbox',{name:'Nome do jogador (opcional)'})
 await expect(player).toHaveAccessibleDescription(/treino pessoal/)
 await player.fill('Aluno H4 Pessoal')
 await page.getByLabel('PGN',{exact:true}).fill(pgn)
 await page.locator('#pgn-import').getByRole('button',{name:'Importar',exact:true}).tap()
 await expect(page.getByRole('status').filter({hasText:'0 novas · 1 existentes'})).toBeVisible()
 const associated=await (await request.get(query)).json()
 expect(associated).toHaveLength(1)
 expect(associated[0]).toMatchObject({id:original[0].id,player_color:'black'})

 const queued=await request.post('/api/analysis/queue',{data:{game_id:original[0].id,level:'deep'}})
 expect(queued.ok()).toBeTruthy()
 await expect.poll(async()=>{
  const jobs=await (await request.get('/api/analysis/jobs')).json()
  return jobs.jobs.find((job:{game_id:number})=>job.game_id===original[0].id)?.status
 },{timeout:30_000}).toBe('done')
 await page.goto('/?page=training')
 await page.getByLabel('Minhas partidas',{exact:true}).check()
 await page.getByRole('button',{name:'Iniciar sessão'}).tap()
 await expect(page.getByText('Nenhuma posição compatível.',{exact:false})).toBeVisible()
 await page.getByRole('button',{name:'Gerar das minhas partidas',exact:true}).tap()
 await expect(page.getByRole('status')).toContainText(/[1-9]\d* novos exercícios/)
 await page.getByRole('button',{name:'Iniciar sessão'}).tap()
 await expect(page.locator('.puzzle-workspace')).toBeVisible()
})

test('keeps the active model move out of the accessible tree until requested', async ({page},info) => {
 const position={ply:108,fen:'8/8/4k3/8/8/3K4/8/8 w - - 0 55',next_uci:'d3e4',next_san:'Ke4'}
 await page.route('**/api/explorer/thematic-games?*',route=>route.fulfill({json:{
  games:[{...position,id:1,white:'Smyslov',black:'Stahlberg',result:'1-0',played_at:null,master:1,playable:false,
   squares:[],model_color:'white',theme_color:'white',model_player:'Smyslov',opening:null,eco:null,
   example:{...position,label:'Avanço do rei'}}],players:['Smyslov'],total:1,indexing:false,pending:null
 }}))
 await page.goto('/?page=models')
 const example=page.locator('.model-example')
 const reveal=page.getByLabel('Mostrar lance da partida')
 await expect(example).toContainText('Avanço do rei')
 await expect(reveal).not.toBeChecked()
 expect(await example.ariaSnapshot()).not.toContain('Ke4')
 await expect(example).not.toContainText('Ke4')
 await page.screenshot({path:info.outputPath('partida-modelo-oculta.png'),fullPage:true})
 await reveal.check()
 await expect(example).toContainText('55. Ke4')
 expect(await example.ariaSnapshot()).toContain('Ke4')
 await page.screenshot({path:info.outputPath('partida-modelo-revelada.png'),fullPage:true})
 await reveal.uncheck()
 await expect(example).not.toContainText('Ke4')
})
