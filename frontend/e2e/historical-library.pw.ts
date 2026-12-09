import {test,expect} from '@playwright/test'
test('historical career and title events are separate and need no manual import',async({page,request},testInfo)=>{
 const pgn='[Event "World Championship Match"]\n[Site "Reykjavik ISL"]\n[Date "1972.07.11"]\n[White "Fischer"]\n[Black "Spassky"]\n[Result "*"]\n\n1. e4 e5 *'
 for(const [edition,provenance] of [['Champion:Fischer','https://www.pgnmentor.com/players/Fischer.zip'],['WorldChamp1972','https://www.pgnmentor.com/events/WorldChamp1972.pgn']]){
   const r=await request.post('/api/historical/import',{data:{edition,provenance,pgn}});expect(r.ok()).toBeTruthy()
 }
 await page.goto('/?page=historical')
 await expect(page.getByRole('heading',{name:'Bobby Fischer'})).toBeVisible()
 await expect(page.getByRole('button',{name:'Importar todos'})).toHaveCount(0)
 await page.locator('.champion-card').filter({hasText:'Bobby Fischer'}).getByRole('button',{name:'Ver partidas'}).click()
 await expect(page.getByRole('heading',{name:'Bobby Fischer',exact:true})).toBeVisible()
 await page.getByRole('link',{name:'Rever',exact:true}).first().click()
 await expect(page.getByRole('heading',{name:'Fischer × Spassky'})).toBeVisible()
 await expect(page.getByRole('link',{name:'Exportar PGN'})).toHaveCount(0)
 await page.getByRole('button',{name:'← História'}).click()
 await page.getByRole('button',{name:'Campeonatos Mundiais',exact:true}).click()
 await page.getByRole('textbox',{name:'Buscar edição'}).fill('1972')
 await expect(page.getByRole('heading',{name:'Bobby Fischer',exact:true})).toHaveCount(0)
 await expect(page.getByRole('button',{name:/Campeonato Mundial 1972.*Ver partidas/})).toBeEnabled()
 await page.screenshot({path:testInfo.outputPath('historia-desktop.png')})
 await page.getByRole('button',{name:/Campeonato Mundial 1972.*Ver partidas/}).click()
 await expect(page.getByRole('link',{name:'Rever',exact:true})).toBeVisible()
 await page.getByRole('button',{name:'← Todas as edições'}).click()
 await expect(page.getByRole('heading',{name:'Campeonatos Mundiais',exact:true})).toBeVisible()
})

test('História reúne as seis categorias e abre os links antigos de Eventos',async({page},testInfo)=>{
 await page.setViewportSize({width:390,height:844})
 await page.goto('/?page=events')
 await expect(page).toHaveURL(/page=historical/)
 await page.getByRole('button',{name:'☰ Menu'}).click()
 const navigation=page.getByRole('navigation',{name:'Navegação principal'})
 await expect(navigation.getByRole('button',{name:'História',exact:true})).toHaveCount(1)
 await expect(navigation.getByRole('button',{name:'Eventos',exact:true})).toHaveCount(0)
 await page.getByRole('button',{name:'☰ Menu'}).click()
 const categories=page.getByRole('group',{name:'Categorias do acervo histórico'})
 await expect(categories.getByRole('button')).toHaveCount(6)
 for(const [title,label] of [['Copa do Mundo','Copa do Mundo 2025'],['Torneio de Candidatos','Candidatos 2026'],['Olimpíadas','Olimpíada 2026']]){
  await categories.getByRole('button',{name:title,exact:true}).click()
  await expect(page.getByRole('heading',{name:title,exact:true})).toBeVisible()
  await expect(page.getByRole('button',{name:new RegExp(label)}).first()).toBeVisible()
 }
 await categories.getByRole('button',{name:'Outras Coleções',exact:true}).click()
 await expect(page.getByText('Importar coleção (PGN)')).toBeVisible()
 await expect(page.getByText(/Acervo preparado|edições disponíveis localmente|preparação automática/)).toHaveCount(0)
 expect(await page.evaluate(()=>document.documentElement.scrollWidth)).toBeLessThanOrEqual(390)
 await page.screenshot({path:testInfo.outputPath('historia-mobile.png')})
})

test('a revisão de uma partida retorna à edição e à lista de partidas',async({page,request})=>{
 const pgn='[White "Jogador da Copa"]\n[Black "Adversário"]\n[Result "*"]\n\n1. e4 e5 *'
 const imported=await request.post('/api/historical/import',{data:{edition:'Copa QA',provenance:'Arquivo de teste',pgn}})
 expect(imported.ok()).toBeTruthy()
 const {corpus_id}=await imported.json()
 const [game]=await (await request.get('/api/historical/games?corpus_id='+corpus_id)).json()
 const event={key:'WorldCup2023',kind:'cup',label:'Copa do Mundo 2023',year:2023,format:'knockout',section:'open',
  imported:1,available:true,url:'https://www.pgnmentor.com/events/WorldCup2023.pgn',error:'ERRO_INTERNO_QA'}
 await page.route('**/api/events',route=>route.fulfill({json:[event]}))
 await page.route('**/api/events/WorldCup2023',route=>route.fulfill({json:{
  event,games:[{...game,round_label:'1',playable:true}],matches:[],players:[],teams:[],
  import_status:{rejected:1,error:'ERRO_INTERNO_QA'},
 }}))
 await page.goto('/?page=historical&kind=cup')
 await page.getByRole('button',{name:/Copa do Mundo 2023/}).click()
 await expect(page.getByRole('heading',{name:'Copa do Mundo 2023',exact:true})).toBeVisible()
 await page.getByRole('main').getByRole('button',{name:'Partidas',exact:true}).click()
 await expect(page.getByText('ERRO_INTERNO_QA')).toHaveCount(0)
 await page.getByRole('link',{name:'Ver partida'}).click()
 await expect(page.getByRole('heading',{name:'Jogador da Copa × Adversário'})).toBeVisible()
 await page.getByRole('button',{name:'← História'}).click()
 await expect(page.getByRole('heading',{name:'Copa do Mundo 2023'})).toBeVisible()
 await expect(page.getByRole('link',{name:'Ver partida'})).toBeVisible()
})
