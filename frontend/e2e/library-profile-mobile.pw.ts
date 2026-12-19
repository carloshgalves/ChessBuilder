import {expect,test} from '@playwright/test'

test.use({viewport:{width:390,height:844},hasTouch:true,isMobile:true})

test('library exposes the loss and opens its review at 390px',async({page,request},info)=>{
 const white='JogadorBibliotecaMovel'
 const black='AdversarioBibliotecaMovel'
 const pgn=`[White "${white}"]\n[Black "${black}"]\n[Result "0-1"]\n\n1. e4 e5 0-1`
 expect((await request.post('/api/import/pgn',{data:{pgn,username:white}})).ok()).toBeTruthy()
 await page.goto('/?page=library')
 await page.getByRole('textbox',{name:'Jogador',exact:true}).fill(white)
 const action=page.getByRole('button',{name:`Revisar partida: ${white} × ${black} · 0-1`})
 const row=page.getByRole('row').filter({has:action})
 for(const target of [row.getByText(white,{exact:true}),row.getByText(black,{exact:true}),row.getByText('0-1',{exact:true}),action]){
  await expect(target).toBeVisible()
  const bounds=await target.boundingBox()
  expect(bounds!.x).toBeGreaterThanOrEqual(0)
  expect(bounds!.x+bounds!.width).toBeLessThanOrEqual(390)
 }
 await expect.poll(()=>page.evaluate(()=>document.documentElement.scrollWidth)).toBe(390)
 await expect(action).toHaveText('Revisar')
 await page.screenshot({path:info.outputPath('biblioteca-390.png'),fullPage:true})
 await action.tap()
 const heading=page.getByRole('heading',{name:`${white} × ${black}`})
 await expect(heading).toBeVisible()
 await page.reload()
 await expect(heading).toBeVisible()

 await page.setViewportSize({width:1440,height:900})
 await page.goto('/?page=library')
 await expect(page.getByRole('combobox',{name:'Conta'})).toBeVisible()
 for(const name of [/^Data/,'Brancas','Pretas','Resultado','Ritmo','Abertura','Análise']){
  await expect(page.getByRole('columnheader',{name,exact:true})).toBeVisible()
 }
})

test('profile tables keep information and empty states accessible at 390px',async({page},info)=>{
 const empty={external_id:null,ratings:null,fetched:null,results:[]}
 await page.route('**/api/my-profile',route=>route.fulfill({json:{
  name:'Perfil de teste',cbx:empty,events:[],'chess.com':[],
  fide:{...empty,results:[{event_id:1,title:'Torneio de teste',url:'#resultado',rank:2,points:5.5,rating_international:1900,performance:2050,rating_change:24}]},
  lichess:[{id:1,username:'PerfilMovel',modes:{rapid:{games:12,wins:7,draws:2,losses:3,last_rating:1820,rating_date:'2026-12-19'}}}]
 }}))
 await page.goto('/?page=profile')
 await expect(page.getByRole('columnheader',{name:'Variação publicada'})).toHaveCount(1)

 const result=page.getByRole('cell',{name:'24',exact:true})
 await expect(result).toBeVisible()
 const bounds=await result.boundingBox()
 expect(bounds!.x+bounds!.width).toBeLessThanOrEqual(390)
 await expect.poll(()=>page.evaluate(()=>document.documentElement.scrollWidth)).toBe(390)
 const event=page.getByRole('link',{name:'Torneio de teste'})
 await page.getByRole('textbox',{name:'FIDE ID'}).focus()
 await page.keyboard.press('Tab')
 await expect(event).toBeFocused()
 const [resultPage]=await Promise.all([page.waitForEvent('popup'),event.tap()])
 await expect(resultPage).toHaveURL(/#resultado$/)
 await resultPage.close()
 await page.screenshot({path:info.outputPath('perfil-390.png'),fullPage:true})
 await page.getByRole('button',{name:'CBX',exact:true}).tap()
 await expect(page.getByText('Nenhum resultado vinculado.')).toBeVisible()
 await page.getByRole('button',{name:'Lichess',exact:true}).tap()
 await expect(page.getByRole('columnheader',{name:'Último rating'})).toHaveCount(1)
 await expect(page.getByRole('cell',{name:'1820 · 2026-12-19'})).toBeVisible()
 await expect(page.getByRole('cell',{name:'3',exact:true})).toBeVisible()
 await expect.poll(()=>page.evaluate(()=>document.documentElement.scrollWidth)).toBe(390)
 await page.getByRole('button',{name:'Chess.com',exact:true}).tap()
 await expect(page.getByText('Nenhuma conta importada.')).toBeVisible()
})

test('library separates pending, failure and empty states and retries', async ({page}) => {
 let releaseRequest!: () => void
 const pending = new Promise<void>(resolve => { releaseRequest = resolve })
 let requests = 0
 const detail = 'Biblioteca temporariamente indisponível.'
 await page.route('**/api/games?*', async route => {
  requests++
  if(requests === 1){
   await pending
   await route.fulfill({status:503,json:{detail}})
   return
  }
  await route.fulfill({json:[]})
 })
 await page.goto('/?page=library')
 const empty = page.getByText('Nenhuma partida encontrada.', {exact:true})
 try{
  await expect(page.getByRole('status')).toHaveText('Carregando partidas…')
  await expect(empty).toHaveCount(0)
 }finally{
  releaseRequest()
 }
 await expect(page.getByRole('alert')).toHaveText(detail)
 await expect(empty).toHaveCount(0)
 await page.getByRole('button',{name:'Tentar novamente'}).tap()
 await expect(empty).toBeVisible()
 await expect(page.getByRole('alert')).toHaveCount(0)
 expect(requests).toBe(2)
})
