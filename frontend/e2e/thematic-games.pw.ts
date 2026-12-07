import {readFileSync} from 'node:fs'
import {expect,test} from '@playwright/test'

test.beforeAll(async({request})=>{
 const pgn=readFileSync(new URL('../../tests/fixtures/model_games.pgn',import.meta.url),'utf8')
 const seeded=await request.post('/api/historical/import',{data:{edition:'Browser test',provenance:'Local fixture',pgn}})
 expect(seeded.ok()).toBeTruthy()
 const openings='[White "GM Caro Test"]\n[Black "Opponent"]\n[WhiteTitle "GM"]\n\n1. e4 c6 2. d4 d5 3. e5 Bf5 4. Nf3 *\n\n[White "Different branch"]\n[Black "Opponent"]\n[WhiteTitle "GM"]\n\n1. e4 c6 2. d4 d5 3. e5 c5 4. c3 *'
 expect((await request.post('/api/import/pgn',{data:{username:'GM Caro Test',pgn:openings}})).ok()).toBeTruthy()
 const pin='[White "GM Pin Test"]\n[Black "Opponent"]\n[WhiteTitle "GM"]\n[SetUp "1"]\n[FEN "3qk3/8/4n3/8/8/8/Q5PP/R5K1 w - - 0 20"]\n\n20. Re1 Kf7 *'
 expect((await request.post('/api/import/pgn',{data:{username:'GM Pin Test',pgn:pin}})).ok()).toBeTruthy()
})

test('Aberturas encontra somente a linha escolhida da Caro-Kann',async({page})=>{
 await page.goto('/?page=repertoire')
 await page.getByRole('button',{name:'Partidas modelo',exact:true}).click()
 await page.getByRole('combobox',{name:'Variante',exact:true}).selectOption('Variante do Avanço')
 await page.getByRole('button',{name:'3… Bf5',exact:true}).click()
 await expect(page.locator('.model-results')).toContainText('GM Caro Test',{timeout:10000})
 await expect(page.locator('.model-results')).not.toContainText('Different branch')
 await expect(page.getByLabel('Tema da posição')).toHaveCount(0)
 await page.getByRole('link',{name:'Ver partida',exact:true}).click()
 await expect(page).toHaveURL(/ply=6/)
 await page.getByRole('button',{name:'← Aberturas'}).click()
 await expect(page.locator('.model-heading')).toContainText('3. e5 Bf5')
})

test('Meio-jogo alterna estratégia e tática e abre a cravada no lance certo',async({page})=>{
 await page.goto('/?page=training')
 await page.getByRole('button',{name:'Meio-jogo',exact:true}).click()
 await expect(page.getByRole('button',{name:'Estratégia',exact:true})).toHaveAttribute('aria-pressed','true')
 await page.getByLabel('Cor do modelo').selectOption('black')
 await page.getByRole('combobox',{name:'Jogador modelo',exact:true}).selectOption('Anatoly Karpov')
 await page.getByRole('button',{name:/1981 · Pretas de Anatoly Karpov/}).click()
 await expect(page.locator('.model-plan')).toContainText('24… d4')
 await page.getByRole('button',{name:'Tática',exact:true}).click()
 await page.getByLabel('Cor do modelo').selectOption('white')
 await expect(page.getByLabel('Tema da posição')).toHaveValue('pin')
 await page.getByRole('button',{name:/GM Pin Test/}).click()
 await page.getByLabel('Mostrar lance da partida').check()
 await expect(page.locator('.model-position .board-arrows line')).toHaveCount(1)
 await expect(page.locator('.model-position .model-marked')).toHaveCount(3)
 await page.getByRole('link',{name:'Ver partida',exact:true}).click()
 await page.getByRole('button',{name:'← Treino'}).click()
 await expect(page.getByLabel('Tema da posição')).toHaveValue('pin')
})

test('Finais encontra o material de Korchnoi e permite jogar a posição',async({page})=>{
 await page.setViewportSize({width:390,height:844})
 await page.goto('/?page=endgames')
 await page.getByRole('button',{name:'Partidas modelo',exact:true}).click()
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
})
