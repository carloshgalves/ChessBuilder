import {expect,test} from '@playwright/test'

test('agenda conserva o formulário na falha de escrita e recupera a lista sem reenviar a inscrição',async({page})=>{
 let entry:Record<string,unknown>|undefined
 let writes=0
 let finishWrite!:()=>void
 let failReload!:()=>void
 const writing=new Promise<void>(resolve=>{finishWrite=resolve})
 const refreshing=new Promise<void>(resolve=>{failReload=resolve})
 let failAfterWrite=true

 await page.route(/\/api\/my-profile\/calendar(?:\/1)?$/,async route=>{
  if(route.request().method()==='PUT'){
   entry={...route.request().postDataJSON(),id:1}
   return route.fulfill({json:entry})
  }
  if(route.request().method()==='POST'){
   writes++
   if(writes===1)return route.fulfill({status:409,json:{detail:'Conflito de teste'}})
   await writing
   entry={...route.request().postDataJSON(),id:1}
   return route.fulfill({json:entry})
  }
  if(entry&&failAfterWrite){
   await refreshing
   failAfterWrite=false
   return route.fulfill({status:503,json:{detail:'Indisponível'}})
  }
  return route.fulfill({json:entry?[entry]:[]})
 })

 await page.goto('/?page=tournaments')
 await page.getByRole('button',{name:'Calendário',exact:true}).click()
 const calendar=page.locator('.competitive-calendar')
 const name=calendar.getByLabel('Nome',{exact:true})
 const save=calendar.getByRole('button',{name:'Salvar na agenda'})
 const status=calendar.getByRole('status')
 await name.fill('Torneio de teste')
 await calendar.getByLabel('Situação').selectOption('registered')
 await save.click()
 await expect(calendar.getByRole('alert')).toContainText('Falha ao salvar o evento.')
 await expect(name).toHaveValue('Torneio de teste')

 await save.click()
 await expect(status).toHaveText('Salvando evento…')
 await expect(save).toBeDisabled()
 finishWrite()
 await expect(status).toHaveText('Evento salvo. Atualizando a agenda…')
 await expect(name).toHaveValue('Torneio de teste')
 await expect(save).toBeDisabled()
 failReload()

 await expect(status).toHaveText('Evento salvo.')
 await expect(calendar.getByRole('alert')).toContainText('Falha ao atualizar a agenda.')
 await expect(name).toHaveValue('')
 await calendar.getByRole('button',{name:'Atualizar agenda'}).click()
 await expect(status).toHaveText('Agenda atualizada.')
 await expect(calendar.getByRole('heading',{name:'Torneio de teste'})).toBeVisible()
 expect(writes).toBe(2)
 await calendar.getByRole('button',{name:'Editar',exact:true}).click()
 await expect(name).toHaveValue('Torneio de teste')
 await expect(calendar.getByLabel('Situação')).toHaveValue('registered')
 await name.fill('Torneio revisado')
 const update=page.waitForRequest(r=>r.url().endsWith('/api/my-profile/calendar/1')&&r.method()==='PUT')
 await save.click()
 expect((await update).postDataJSON()).toMatchObject({name:'Torneio revisado',status:'registered'})
 await expect(status).toHaveText('Evento salvo. Agenda atualizada.')
 await expect(calendar.getByRole('heading',{name:'Torneio revisado'})).toBeVisible()
})
