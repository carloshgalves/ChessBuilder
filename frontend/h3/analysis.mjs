import {Lab,pgn} from '../h2/lab.mjs'
import assert from 'node:assert/strict'
import {setTimeout as sleep} from 'node:timers/promises'
const lab=new Lab('analysis','E3/E4','F1-F3/M3')
try {
  await lab.boot()
  await lab.request('/import/pgn',{pgn,username:'Aluno'})
  await lab.request('/analysis/queue',{game_id:1,level:'deep',threads:1,hash_mb:64,multipv:2})
  const deadline=Date.now()+150000
  let game
  do {
    await sleep(500)
    game=await lab.request('/games/1')
  } while(game.active_job&&Date.now()<deadline)
  assert.equal(game.coverage.saved,7)
  await lab.stop()
  await lab.boot(false,'America/Sao_Paulo',3)
  const saved=await lab.request('/games/1?job_id='+game.job.id)
  assert.deepEqual(saved.metrics,game.metrics)
  const page=lab.page
  const button=name=>page.getByRole('button',{name})
  await page.goto(lab.origin+'/?game=1')
  await button(/^Resumo$/).click()
  await page.getByText(/ACPL.*2\/3/).waitFor()
  await page.getByText(/ACPL.*3\/4/).waitFor()
  await lab.capture('Amostras por métrica')
  await button(/mate contra/).first().click()
  await page.getByText(/Após .*mate contra/).waitFor()
  await lab.capture('Mate por lance')
  await page.goto(lab.origin+'/?page=historical&kind=candidates&edition=Candidates1950')
  const phase=page.getByLabel('Fase',{exact:true})
  for (const [id,n,meetings] of [['main',90,2],['playoff',14,14]]) {
    await phase.selectOption(id)
    await page.getByText(new RegExp('^'+n+' partidas ·')).waitFor()
    await lab.capture(id)
    await button(/Confronto Bronstein.*Boleslavsky/).click()
    await page.getByText('1–'+meetings+' de '+meetings,{exact:true}).waitFor()
    await page.getByRole('link',{name:'Ver partida'}).first().click()
    await button(/← História/).click()
    await page.getByText('1–'+meetings+' de '+meetings,{exact:true}).waitFor()
    assert.equal(await phase.inputValue(),id)
    await button(/^Rodadas$/).click()
    await page.getByRole('combobox',{name:'Rodada',exact:true}).selectOption('1')
    await page.getByRole('link',{name:'Ver partida'}).first().click()
    await button(/← História/).click()
    await page.getByRole('combobox',{name:'Rodada',exact:true}).waitFor()
    assert.equal(await page.getByRole('combobox',{name:'Rodada',exact:true}).inputValue(),'1')
    assert.equal(await phase.inputValue(),id)
    await lab.capture('Rodada 1 '+id)
  }
} catch(e){
  if(lab.page)await lab.capture('Falha').catch(()=>{})
  throw e
} finally {
  await lab.stop()
}
