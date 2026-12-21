import assert from 'node:assert/strict'
import fs from 'node:fs'
import {tmpdir} from 'node:os'
import {join} from 'node:path'
import {contrast} from './contrast.mjs'
import {Lab} from '../h2/lab.mjs'

const output = process.argv[2] ?? fs.mkdtempSync(join(tmpdir(),'chessbuilder-h4-e7-'))
fs.mkdirSync(output,{recursive:true})
const fen='r1bqkb1r/pppp1ppp/2n2n2/4p2Q/2B1P3/8/PPPP1PPP/RNB1K1NR w KQkq - 3 4'
const lab=new Lab('H4-E7','H4','J10 · J12')
const report={}
const button=name=>lab.page.getByRole('button',{name,exact:true})
const square=(c)=>lab.page.locator('.cb-board [data-square="'+c+'"]').first()
const go=params=>lab.page.goto(lab.origin+'/?'+params)
const shot=name=>lab.page.screenshot({path:output+'/'+name+'.png',fullPage:true,animations:'disabled'})
try {
 await lab.boot(true)
 await go('page=books')
 const page=lab.page
 await page.getByLabel('Título',{exact:true}).fill('Material H4')
 await page.getByLabel('Autor / edição / origem (opcional)',{exact:true}).fill('Fixture local')
 await page.getByLabel(/^Formato/).selectOption('fen')
 const content=page.getByRole('textbox',{name:'Conteúdo FEN'})
 await content.fill(fen)
 await button('Importar').click()
 await page.getByRole('button',{name:/^1 · A revisar$/}).click()
 await page.getByText('Material H4 · Fixture local',{exact:true}).waitFor()
 await button('Confirmar posição reconhecida').waitFor()
 await button('Confirmar posição reconhecida').click()
 await page.getByRole('link',{name:'Baixar PGN',exact:true}).waitFor()
 const m=(await lab.request('/books'))[0]
 const candidate=(await lab.request('/books/'+m.id+'/candidates'))[0]
 assert.equal(m.provenance,'Fixture local')
 assert.equal(candidate.status,'position')
 const pg=await fetch(lab.origin+'/api/books/candidates/'+candidate.id+'/pgn',{headers:lab.headers})
 assert.equal(pg.status,200)
 assert.ok((await pg.text()).includes('[FEN "'+fen+'"]'))
 report.bookReviewContrast=await contrast(page,'revisão de livro')
 await page.getByLabel(/Soluções do autor/).fill('Qxf7#')
 await page.getByRole('combobox',{name:'Modo',exact:true}).selectOption('author')
 const publication=page.waitForResponse(response=>response.url().endsWith('/candidates/'+candidate.id+'/review'))
 await button('Aprovar exercício').click()
 const published=await (await publication).json()
 assert.ok(published.item_id)
 await page.getByRole('link',{name:'Treinar',exact:true}).first().click()
 await square('h5').click()
 await square('f7').click()
 await page.getByText(/Resolvido sem erros/).waitFor()
 report.bookContrast=await contrast(page,'livro resolvido')
 await shot('livro-resolvido')
 report.book={id:m.id,position:candidate.status,source:m.provenance,export:true,solved:true}

 await go('page=endgames')
 await page.getByRole('button',{name:/Xeque-mates/}).click()
 await page.getByRole('button',{name:/Mate de dama/}).click()
 await page.getByLabel('Posições por série').selectOption('1')
 await button('Iniciar treinamento').click()
 await square('d2').waitFor()
 const answer=page.waitForResponse(r=>/\/api\/training\/attempts\/\d+\/answer$/.test(r.url()))
 await square('d2').click()
 await square('d7').click()
 const move=await (await answer).json()
 assert.equal(move.move_feedback?.uci,'d2d7')
 const exact=!!process.env.CHESSBUILDER_SYZYGY_DIR
 if(exact) {
   assert.equal(move.move_feedback?.outcome,'win')
   assert.equal(move.move_feedback?.source,'syzygy')
 } else assert.equal(move.move_feedback?.outcome,null)
 const feedback=page.locator('.puzzle-board').getByRole('status').filter({hasText:'Qd7:'})
 const expectedFeedback=exact?'Qd7: Ganha':'Qd7: Resultado exato indisponível'
 await feedback.waitFor()
 assert.equal(await feedback.innerText(),expectedFeedback)
 await button('Posição inicial').click()
 await feedback.waitFor({state:'hidden'})
 await button('Posição atual').click()
 await feedback.waitFor()
 assert.equal(await feedback.innerText(),expectedFeedback)
 report.endgameContrast=await contrast(page,'feedback de final')
 await shot(exact?'final-syzygy':'final-sem-tablebase')
 const item=(await lab.request('/endgames/prepare',{key:'queen'})).item_id
 await lab.stop()
 await lab.boot(true)
 const reopened=await lab.request('/training/items/'+item+'/start',{})
 assert.deepEqual(reopened.move_feedback,move.move_feedback)
 await go('page=books')
 await button('Material H4').click()
 await lab.page.getByText('Material H4 · Fixture local',{exact:true}).waitFor()
 assert.equal((await lab.request('/books/'+m.id+'/candidates'))[0].item_id,published.item_id)
 report.book.resumed=true
 report.endgame={exact,feedback:move.move_feedback,resumed:true}
} finally {
 await lab.stop()
}
fs.writeFileSync(join(output,'results.json'),JSON.stringify(report,null,2))
console.log(JSON.stringify({output,book:report.book,endgame:report.endgame},null,2))
assert.deepEqual([report.bookReviewContrast,report.bookContrast,report.endgameContrast].flatMap(check=>check.violations),[])
