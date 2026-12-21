import fs from 'node:fs'
import assert from 'node:assert/strict'
import {tmpdir} from 'node:os'
import {join} from 'node:path'
import {Lab,pgn} from '../h2/lab.mjs'
import {contrast} from './contrast.mjs'

const out=process.argv[2]??fs.mkdtempSync(join(tmpdir(),'chessbuilder-h4-layout-'))
const failures=[]
fs.mkdirSync(out,{recursive:true})
const pages=['dashboard','import','library','review','analysis','coach','training','woodpecker','repertoire','endgames','historical','models','books','profile','tournaments']
const boardPages=new Set(['review','repertoire','endgames','models'])
for(const mobile of [true,false]){
 const report=[]
 const lab=new Lab('H4-layout','H4','Consistência transversal')
 try{
  await lab.boot(mobile)
  await lab.request('/import/pgn',{pgn,username:'Aluno'})
  await lab.request('/import/sync',{source:'chess.com',username:'aluno-h4'})
  const game=(await lab.request('/games?source=pgn'))[0]
  for(const module of pages){
   const query=module==='review'?'game='+game.id+'&ply=7':'page='+module
   await lab.page.goto(lab.origin+'/?'+query)
   await lab.page.locator('main').waitFor()
   if(boardPages.has(module))await lab.page.locator('main .cb-board').first().waitFor()
   await lab.page.waitForLoadState('networkidle')
   const record=await lab.page.evaluate(()=>{
    const main=document.querySelector('main')
    const visible=el=>{const r=el.getBoundingClientRect();return r.width>0&&r.height>0&&getComputedStyle(el).visibility!=='hidden'}
    const outside=el=>{const r=el.getBoundingClientRect();return r.left< -1||r.right>innerWidth+1}
    const cropped=[...main.querySelectorAll('select')].filter(visible).flatMap(el=>{
      const label=el.selectedOptions[0]?.textContent||''
      const box=el.closest('.model-select')
      const display=box?.querySelector('span[aria-hidden=true]')
      if(display){
        const area=box.getBoundingClientRect()
        const range=document.createRange()
        range.selectNodeContents(display)
        const clips=[...range.getClientRects()].some(r=>r.left<area.left-1||r.right>area.right+1||r.bottom>area.bottom+1)
        return clips?[label]:[]
      }
      const ctx=document.createElement('canvas').getContext('2d')
      ctx.font=getComputedStyle(el).font
      return ctx.measureText(label).width+26>el.clientWidth?[label]:[]
    })
    const score=main.querySelector('.review-score-strip')
    const scoreArea=score?.getBoundingClientRect()
    const scoreClipped=score&&[...score.querySelectorAll('span,strong,small')].some(el=>{
     const box=el.getBoundingClientRect()
     return box.left<scoreArea.left||box.right>scoreArea.right||
       box.top<scoreArea.top||box.bottom>scoreArea.bottom
    })
    return {scoreClipped:!!scoreClipped,width:innerWidth, overflow:document.documentElement.scrollWidth-innerWidth,
      board:[...main.querySelectorAll('.cb-board')].filter(visible).length,
      outside:[...main.querySelectorAll('input,button,select,textarea,a')].filter(visible).filter(outside).length,
      cropped,alerts:[...main.querySelectorAll('[role=alert]')].filter(visible).map(x=>x.textContent)}
   })
   const colors=await contrast(lab.page,module)
   report.push({module,...record,contrast:colors})
   if(record.overflow>1||record.outside||record.cropped.length||record.scoreClipped||colors.violations.length)
    failures.push({module,width:record.width,overflow:record.overflow,outside:record.outside,
     cropped:record.cropped,scoreClipped:record.scoreClipped,contrast:colors.violations})
   if(['dashboard','models','books','review'].includes(module))
    await lab.page.screenshot({path:out+'/'+(mobile?'390':'1440')+'-'+module+'.png',animations:'disabled',fullPage:true})
  }
 }finally{await lab.stop()}
 fs.writeFileSync(out+'/'+(mobile?'390':'1440')+'.json',JSON.stringify(report,null,2))
}

console.log(out)
assert.deepEqual(failures,[], 'Regressões de responsividade ou contraste')
