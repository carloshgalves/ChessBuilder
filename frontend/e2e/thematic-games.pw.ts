import {readFileSync} from 'node:fs'
import {expect,test} from '@playwright/test'

test.beforeAll(async({request})=>{
 const pgn=readFileSync(new URL('../../tests/fixtures/model_games.pgn',import.meta.url),'utf8')
 const seeded=await request.post('/api/historical/import',{data:{edition:'Browser test',provenance:'Local fixture',pgn}})
 expect(seeded.ok()).toBeTruthy()
 const openings='[White "GM Caro Test"]\n[Black "Opponent"]\n[WhiteTitle "GM"]\n\n1. e4 c6 2. d4 d5 3. e5 Bf5 4. Nf3 *\n\n[White "Different branch"]\n[Black "Opponent"]\n[WhiteTitle "GM"]\n\n1. e4 c6 2. d4 d5 3. e5 c5 4. c3 *'
 expect((await request.post('/api/import/pgn',{data:{username:'GM Caro Test',pgn:openings}})).ok()).toBeTruthy()
 const sicilian='[White "GM Dragon Test"]\n[Black "Opponent"]\n[WhiteTitle "GM"]\n\n1. e4 c5 2. Nf3 d6 3. d4 cxd4 4. Nxd4 Nf6 5. Nc3 g6 6. Be3 *\n\n[White "GM Najdorf Test"]\n[Black "Opponent"]\n[WhiteTitle "GM"]\n\n1. e4 c5 2. Nf3 d6 3. d4 cxd4 4. Nxd4 Nf6 5. Nc3 a6 6. Be3 *'
 expect((await request.post('/api/import/pgn',{data:{username:'GM Dragon Test',pgn:sicilian}})).ok()).toBeTruthy()
 const pin='[White "GM Pin Test"]\n[Black "Opponent"]\n[WhiteTitle "GM"]\n[SetUp "1"]\n[FEN "3qk3/8/4n3/8/8/8/Q5PP/R5K1 w - - 0 20"]\n\n20. Re1 Kf7 *'
 expect((await request.post('/api/import/pgn',{data:{username:'GM Pin Test',pgn:pin}})).ok()).toBeTruthy()
})

test('Aberturas encontra somente a linha escolhida da Caro-Kann',async({page})=>{
 await page.goto('/?page=repertoire')
 await expect(page.getByRole('main').getByRole('button',{name:'Partidas modelo',exact:true})).toHaveCount(0)
 await page.getByRole('button',{name:'2. d4',exact:true}).click()
 await page.getByRole('button',{name:'2… d5',exact:true}).click()
 await expect(page.getByRole('button',{name:'3. exd5',exact:true})).toBeVisible()
 await page.getByRole('button',{name:'3. e5',exact:true}).click()
 await expect(page.getByRole('combobox',{name:'Variante',exact:true})).toHaveValue('Variante do Avanço')
 await expect(page.getByRole('button',{name:'3… c5',exact:true})).toBeVisible()
 await page.getByRole('button',{name:'3… Bf5',exact:true}).click()
 await expect(page.getByRole('button',{name:'4. Nf3',exact:true})).toBeVisible()
 await expect(page.getByRole('combobox',{name:'Variante',exact:true})).toHaveValue('Variante do Avanço — 3...Bf5')
 await page.getByRole('button',{name:'4. Nf3',exact:true}).click()
 await page.getByRole('button',{name:'Ver partidas desta linha',exact:true}).click()
 await expect(page.locator('.model-results')).toContainText('GM Caro Test',{timeout:10000})
 await expect(page.locator('.model-results')).not.toContainText('Different branch')
 await expect(page.getByLabel('Tema da posição')).toHaveCount(0)
 await page.getByRole('link',{name:'Ver partida',exact:true}).click()
 await expect(page).toHaveURL(/ply=7/)
 await page.getByRole('button',{name:'← Aberturas'}).click()
 await expect(page.locator('.model-heading')).toContainText('3. e5 Bf5')
 await page.getByRole('link',{name:'← Alterar linha'}).click()
 await expect(page.getByRole('button',{name:'4. Nf3',exact:true})).toBeVisible()
 await expect(page.getByRole('combobox',{name:'Variante',exact:true})).toHaveValue('Variante do Avanço — 3...Bf5')
})

test('busca ordens de lances e usa a Siciliana escolhida no treino e nas partidas modelo',async({page})=>{
 await page.goto('/?page=repertoire')
 const search=page.getByRole('searchbox',{name:'Buscar abertura ou variante'})
 await search.fill('1. e4 e5')
 for(const name of ['Abertura Espanhola','Abertura Italiana','Abertura dos Quatro Cavalos','Defesa Petroff']){
  await expect(page.getByRole('button',{name,exact:true})).toBeVisible()
 }
 await page.getByRole('button',{name:'Abertura dos Quatro Cavalos',exact:true}).click()
 await expect(page.getByRole('combobox',{name:'Variante',exact:true}).locator('option',{hasText:'Escocesa'})).toHaveCount(1)
 await page.getByRole('button',{name:'1… e5',exact:true}).click()
 await expect(page.getByRole('heading',{name:'Outras aberturas nesta sequência'})).toBeVisible()
 await expect(page.getByRole('button',{name:'Defesa Petroff',exact:true})).toBeVisible()

 await search.fill('siciliana dragao')
 await page.getByRole('button',{name:'Defesa Siciliana · Dragão',exact:true}).click()
 const variant=page.getByRole('combobox',{name:'Variante',exact:true})
 await expect(variant).toHaveValue('Dragão')
 const practice=page.waitForResponse(r=>r.url().endsWith('/opening-catalog/family/sicilian/practice'))
 await page.getByRole('button',{name:'Treinar no tabuleiro'}).click()
 expect((await (await practice).json()).item_ids).toHaveLength(1)
 await expect(page.locator('.puzzle-workspace')).toContainText('Defesa Siciliana — Dragão')
 await page.locator('.puzzle-workspace').getByRole('button',{name:'← Voltar'}).click()
 await expect(variant).toHaveValue('Dragão')
 await page.getByRole('button',{name:'Ver partidas desta linha',exact:true}).click()
 await expect(page.locator('.model-results')).toContainText('GM Dragon Test',{timeout:10000})
 await expect(page.locator('.model-results')).not.toContainText('GM Najdorf Test')
})

test('Partidas modelo concentra temas posicionais e táticos e restaura os filtros na volta',async({page})=>{
 await page.goto('/?page=training')
 const menu=page.getByRole('navigation',{name:'Navegação principal'})
 await menu.getByRole('button',{name:'Partidas modelo',exact:true}).click()
 await page.getByLabel('Fase',{exact:true}).selectOption('middlegame')
 await page.getByLabel('Tema da posição').selectOption('hanging_pawns')
 await page.getByLabel('Cor do modelo').selectOption('black')
 await page.getByRole('combobox',{name:'Jogador modelo',exact:true}).selectOption('Anatoly Karpov')
 await page.getByRole('button',{name:/1981 · Pretas de Anatoly Karpov/}).click()
 await expect(page.locator('.model-plan')).toContainText('24… d4')
 await page.getByLabel('Tema da posição').selectOption('pin')
 await page.getByLabel('Cor do modelo').selectOption('white')
 await expect(page.getByLabel('Tema da posição')).toHaveValue('pin')
 await page.getByRole('button',{name:/GM Pin Test/}).click()
 await page.getByLabel('Mostrar lance da partida').check()
 await expect(page.locator('.model-position .board-arrows line')).toHaveCount(1)
 await expect(page.locator('.model-position .model-marked')).toHaveCount(3)
 await page.getByRole('link',{name:'Ver partida',exact:true}).click()
 await page.getByRole('button',{name:'← Partidas modelo'}).click()
 await expect(page.getByLabel('Fase',{exact:true})).toHaveValue('middlegame')
 await expect(page.getByLabel('Tema da posição')).toHaveValue('pin')
})

test('Finais encontra o material de Korchnoi e permite jogar a posição',async({page})=>{
 await page.setViewportSize({width:390,height:844})
 await page.goto('/?page=endgames')
 const views=page.getByRole('navigation',{name:'Treinamento de finais'})
 await views.getByRole('link',{name:'Exemplos de finais',exact:true}).click()
 await expect(views.getByRole('link',{name:'Exemplos de finais',exact:true})).toHaveAttribute('aria-current','page')
 const themes=page.getByLabel('Tema da posição')
 await expect(themes.locator('optgroup')).toHaveCount(2)
 await expect(themes.locator('option[value="pin"], option[value="hanging_pawns"]')).toHaveCount(0)
 await expect(page.getByRole('button',{name:/^(Estratégia|Tática)$/})).toHaveCount(0)
 await page.getByLabel('Cor do modelo').selectOption('white')
 await page.getByRole('combobox',{name:'Jogador modelo',exact:true}).selectOption('Viktor Korchnoi')
 await page.getByRole('button',{name:/1987 · Brancas de Viktor Korchnoi/}).click()
 await expect(page.locator('.model-position .model-marked')).toHaveCount(4)
 const fen=await page.locator('.model-position .board').getAttribute('aria-label')
 await expect.poll(()=>page.evaluate(()=>document.documentElement.scrollWidth-window.innerWidth)).toBeLessThanOrEqual(1)
 await page.getByRole('button',{name:'Praticar contra o computador'}).click()
 await expect(page.locator('.model-practice .board')).toHaveAttribute('aria-label',fen!)
 await page.getByRole('button',{name:'← Voltar às partidas modelo'}).click()
 await expect(page.getByRole('combobox',{name:'Jogador modelo',exact:true})).toHaveValue('Viktor Korchnoi')
 await views.getByRole('link',{name:'Treinar finais de partidas'}).click()
 await expect(page.getByRole('heading',{name:'Exercícios com posições de campeões e GMs'})).toBeVisible()
 await page.goBack()
 await expect(themes).toHaveValue('bishop_knight_vs_knights')
})

for(const width of [390,1440]){
 test(`Partidas modelo mostra os filtros e o tabuleiro em ${width}px`,async({page})=>{
  await page.setViewportSize({width,height:width===390?844:900})
  await page.goto('/?page=models&topic=mix')
  const filters=[
   ['Tema da posição','mix','Combinação saudável'],
   ['Fase','any','Todas as fases'],
   ['Abertura','','Todas as aberturas'],
   ['Acervo','masters','Grandes mestres e campeões'],
   ['Cor do modelo','','Ambas as cores'],
   ['Jogador modelo','','Todos os jogadores'],
  ]
  await expect(page.getByRole('combobox',{name:'Tema da posição',exact:true})).toBeEnabled()
  for(const [label,value,text] of filters){
   const select=page.getByRole('combobox',{name:label,exact:true})
   await expect(select).toHaveValue(value)
   const display=select.locator('..').locator('span[aria-hidden=true]')
   await expect(display).toHaveText(text)
   await expect(display).toBeVisible()
   expect(await display.evaluate(e=>{
    const textRange=document.createRange()
    textRange.selectNodeContents(e)
    const box=e.parentElement!.getBoundingClientRect()
    return [...textRange.getClientRects()].every(r=>r.left>=box.left && r.right<=box.right && r.bottom<=box.bottom)
   })).toBe(true)
  }
  await expect(page.locator('.model-position .board')).toBeInViewport({ratio:width===390?1:.5})
  expect(await page.evaluate(()=>document.documentElement.scrollWidth)).toBeLessThanOrEqual(width)
 })
}
