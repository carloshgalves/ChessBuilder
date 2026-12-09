import {test,expect} from '@playwright/test'
test('historical career and title events are separate and need no manual import',async({page,request})=>{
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
 await page.getByRole('button',{name:'Campeonatos mundiais',exact:true}).click()
 await expect(page.getByRole('heading',{name:'Mundial 1972',exact:true})).toBeVisible()
 await expect(page.getByRole('heading',{name:'Bobby Fischer',exact:true})).toHaveCount(0)
 await page.locator('.champion-card').filter({has:page.getByRole('heading',{name:'Mundial 1972',exact:true})}).getByRole('button',{name:'Ver partidas'}).click()
 await expect(page.getByRole('heading',{name:'Fischer × Spassky',exact:true})).toBeVisible()
})
