// Run after python .harness/gate.py build. Upstream HTTP is disabled by the private H2 server.
import {chromium, expect} from '@playwright/test'
import {execFileSync,spawn} from 'node:child_process'
import {once} from 'node:events'
import {mkdtempSync} from 'node:fs'
import {tmpdir} from 'node:os'
import {randomUUID} from 'node:crypto'
import {fileURLToPath} from 'node:url'

const cwd=fileURLToPath(new URL('../../',import.meta.url))
const dir=mkdtempSync(tmpdir()+'/identity-')
console.log(dir)
const env={...process.env,H2_RUN:dir,H2_TOKEN:randomUUID(),H2_DAYS:'0',H2_HISTORY:'0',
 CHESSBUILDER_DATA_DIR:dir+'/db',CHESSBUILDER_AUTO_HISTORY:'0',CHESSBUILDER_AUTO_SYNC:'0'}
const python=process.env.H2_PYTHON||'python'
async function session(check){
 const server=spawn(python,['acceptance/server.py'],{cwd,env})
 server.stderr.pipe(process.stderr)
 let browser
 try{
  const [port]=await once(server.stdout,'data',{signal:AbortSignal.timeout(15000)})
  const baseURL='http://127.0.0.1:'+Number(port)
  browser=await chromium.launch()
  const ctx=await browser.newContext({baseURL})
  await ctx.route('**/*',r=>new URL(r.request().url()).origin===baseURL
   ?r.continue({headers:{...r.request().headers(),'x-h2':env.H2_TOKEN}}):r.abort())
  const page=await ctx.newPage()
  page.setDefaultTimeout(7000)
  await check(page)
 }finally{
  await browser?.close()
  if(server.exitCode===null){const done=once(server,'exit');server.kill();await done}
 }
}

await session(async page=>{
 await page.goto('/?page=import')
 await page.getByLabel('Usuário',{exact:true}).fill('Ausente')
 await page.getByText('Sincronizar histórico').click()
 await expect(page.getByRole('alert')).toContainText('chess.com não encontrou a conta Ausente')
 await page.screenshot({path:dir+'/missing.png'})
})
execFileSync(python,['-c',`
from tests.test_identity import seed
from chessbuilder import db
with db.connect() as c:
    assert not c.execute("SELECT * FROM accounts").fetchall()
seed("lichess",["Ana","Bia"])
`],{cwd,env})
await session(async page=>{
 await page.goto('/?page=dashboard')
 await expect(page.getByText('Partidas entre suas contas · 1')).toBeVisible()
 await page.screenshot({path:dir+'/dashboard.png'})
 await page.getByText('Filtrar resultados').click()
 await page.getByLabel('Conta',{exact:true}).selectOption('1')
 await page.getByLabel('Cor',{exact:true}).selectOption('black')
 await expect(page.locator('.stat').filter({hasText:'Partidas importadas'}).locator('strong')).toHaveText('1')
 await page.goto('/?page=library')
 await page.getByLabel('Conta',{exact:true}).selectOption('1')
 await page.getByLabel('color',{exact:true}).selectOption('black')
 await expect(page.locator('.game-table tbody tr')).toHaveCount(1)
 await expect(page.locator('.game-table')).toContainText('Clara')
 await page.goto('/?page=analysis')
 await page.getByLabel('Conta',{exact:true}).selectOption('2')
 await page.getByLabel('Cor',{exact:true}).selectOption('white')
 await expect(page.locator('.analysis-preview')).toContainText('0 encontradas')
 await page.goto('/?page=tournaments')
 await page.getByText('Iniciar partida competitiva').click()
 await expect(page.getByText('Encerrei a partida')).toBeVisible()
})
await session(async page=>{
 await page.goto('/?page=analysis')
 await expect(page.getByText('Encerrei a partida')).toBeVisible()
 await expect(page.locator('.analysis-preview')).toHaveCount(0)
 await page.screenshot({path:dir+'/locked.png'})
 await page.getByText('Encerrei a partida').click()
 await expect(page.locator('.analysis-preview')).toContainText('2 encontradas')
})
