// Run after npm run build from the repository root.
import {chromium,expect} from '@playwright/test'
import {spawn,execFileSync} from 'node:child_process'
import {once} from 'node:events'
import {randomUUID} from 'node:crypto'
import {mkdtempSync} from 'node:fs'
import {tmpdir} from 'node:os'
import {setTimeout as delay} from 'node:timers/promises'
import {pgn} from '../h2/lab.mjs'

const dir=mkdtempSync(tmpdir()+'/dates-')
console.log(dir)
const tournament={name:'Aberto H0',player:'Aluno',start_date:'2027-02-01',end_date:'2027-02-03'}
const title='A'.repeat(200)
for(const [timezoneId,width] of [['America/Sao_Paulo',390],['UTC',1440],['America/Sao_Paulo',1440]]){
 const token=randomUUID()
 const api=spawn('python',['acceptance/server.py'],{env:{PATH:process.env.PATH,HOME:dir,H2_RUN:dir,H2_TOKEN:token,H2_DAYS:'0',H2_HISTORY:'0'}})
 api.stderr.pipe(process.stderr)
 let browser
 try{
  const [port]=await once(api.stdout,'data',{signal:AbortSignal.timeout(15000)})
  const origin='http://127.0.0.1:'+Number(port)
  browser=await chromium.launch()
  const page=await browser.newPage({timezoneId,viewport:{width,height:900},locale:'pt-BR'})
  await page.route('**/*',route=>new URL(route.request().url()).origin===origin?
    route.continue({headers:{...route.request().headers(),'x-h2':token}}):route.abort())
  const headers={'x-h2':token}
  const req=async(path,data,method=data?'POST':'GET')=>{
   const r=await page.request.fetch(origin+'/api/'+path,{headers,method,data})
   expect(r.ok(),path).toBe(true)
   return r.json()
  }
  for(let i=0;i<100;i++){
   try{await req('health');break}catch{await delay(100)}
  }
  if(width===390){
   await req('import/pgn',{pgn})
   await req('import/pgn',{pgn:pgn.replace('[Date ', '[UTCTime "00:00:00"]\n[UTCDate ')})
   const t=await req('tournaments',tournament)
   await req('my-profile/calendar',{...tournament,tournament_id:t.id,notes:'levar relógio',status:'registered'})
   await req('my-profile/calendar',{...tournament,status:'interested'})
   await req('my-profile/calendar',{...tournament,name:title,status:'interested'})
   await req('tournaments/'+t.id,{...tournament,end_date:'2027-02-04'},'PUT')
  }
  expect((await req('tournaments/1')).end_date).toBe('2027-02-04')
  expect((await req('tournaments'))[0].end_date).toBe('2027-02-04')
  const persisted=JSON.parse(execFileSync('python',['-c',`
import json,sqlite3,sys
with sqlite3.connect("file:"+sys.argv[1]+"?mode=ro",uri=True) as c:
    assert c.execute("pragma integrity_check").fetchone()[0]=="ok"
    assert not c.execute("pragma foreign_key_check").fetchall()
    print(json.dumps([c.execute("select id,played_at from games order by id").fetchall(),
        c.execute("select id,tournament_id,end_date,notes from competitive_calendar order by id").fetchall()]))
`,dir+'/db/chessbuilder.sqlite3'],{encoding:'utf8'}))
  expect(persisted).toEqual([[[1,'2026-12-01'],[2,'2026-12-01T00:00:00+00:00']],
   [[1,1,'2027-02-04','levar relógio'],[2,null,'2027-02-03',''],[3,null,'2027-02-03','']]])
  await page.goto(origin+'/?page=library')
  const table=page.locator('.game-table tbody')
  const instant=timezoneId==='UTC'?'01/12/2026, 00:00:00':'30/11/2026, 21:00:00'
  await expect(table).toContainText(instant)
  await table.getByRole('row').filter({hasText:instant}).getByRole('button',{name:/^Revisar partida:/}).click()
  await expect(page.locator('.review-workspace')).toContainText(instant)
  await page.getByRole('button',{name:'← Partidas'}).click()
  const civil=table.getByText('01/12/2026',{exact:true})
  for(const input of await page.locator('.library-filters input[type=date]').all())await input.fill('2026-12-01')
  await expect(table.locator('tr')).toHaveCount(timezoneId==='UTC'?2:1)
  await table.getByRole('row').filter({has:page.getByText('01/12/2026',{exact:true})}).getByRole('button',{name:/^Revisar partida:/}).click()
  await expect(page.locator('.review-workspace').getByText('01/12/2026',{exact:true})).toBeVisible()
  await page.getByRole('button',{name:'← Partidas'}).click()
  await expect(civil).toBeVisible()
  await page.goto(origin+'/?page=tournaments')
  await page.getByRole('button',{name:'Calendário',exact:true}).click()
  const agenda=page.locator('.competitive-calendar')
  await expect(agenda).toContainText(title)
  await expect(agenda).toContainText('2027-02-04')
  await expect(agenda).toContainText('2027-02-03')
  await expect(agenda).toContainText('levar relógio')
  await page.screenshot({path:dir+'/'+width+'.png',fullPage:true})
  expect(await page.evaluate(()=>document.documentElement.scrollWidth)).toBe(width)
  expect(await agenda.locator('button,select,input,textarea').evaluateAll(nodes=>nodes.every(n=>{
   const r=n.getBoundingClientRect()
   return r.left>=0&&r.right<=innerWidth&&r.width>0&&r.height>0
  }))).toBe(true)
  await agenda.getByRole('button',{name:'Inscritos'}).click()
  await expect(agenda).not.toContainText('2027-02-03')
  await expect(agenda).toContainText('2027-02-04')
  console.log('OK',timezoneId,width)
 }finally{
  await browser?.close()
  if(api.exitCode===null){const done=once(api,'exit');api.kill();await done}
 }
}
