import {test,expect} from '@playwright/test'
test('workspace navigation and theme persist',async({page})=>{
 await page.goto('/')
 await page.getByLabel('Tema da interface').selectOption('forest')
 await expect(page.locator('.workspace')).toHaveAttribute('data-workspace-theme','forest')
 await page.getByRole('button',{name:'História',exact:true}).click()
 await expect(page.getByRole('heading',{name:'História',exact:true})).toBeVisible()
 await expect(page.getByRole('heading',{name:'Magnus Carlsen'})).toBeVisible()
 await page.reload()
 await expect(page.getByRole('heading',{name:'História',exact:true})).toBeVisible()
 await expect(page.locator('.workspace')).toHaveAttribute('data-workspace-theme','forest')
 await page.getByRole('button',{name:'Recolher navegação'}).click()
 await expect(page.locator('.workspace')).toHaveClass(/nav-compact/)
 await page.getByRole('button',{name:'Partidas',exact:true}).click()
 await expect(page.getByRole('heading',{name:'Partidas',exact:true})).toBeVisible()
})

test('a importação de partidas encaminha posições com fonte para Livros',async({page})=>{
 await page.goto('/?page=import')
 await expect(page.getByRole('heading',{name:'Arquivo PGN'})).toBeVisible()
 await page.getByRole('link',{name:'importe material de estudo (PGN, FEN ou livro em PDF)'}).click()
 await expect(page).toHaveURL(/\?page=books$/)
 await expect(page.getByRole('heading',{name:'Livros e materiais particulares'})).toBeVisible()
})
