import {test,expect} from '@playwright/test'

const initial='rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1'
const e4='rnbqkbnr/pppppppp/8/8/4P3/8/PPPP1PPP/RNBQKBNR b KQkq - 0 1'
const e5='rnbqkbnr/pppp1ppp/8/4p3/4P3/8/PPPP1PPP/RNBQKBNR w KQkq - 0 2'
const nf3='rnbqkbnr/pppp1ppp/8/4p3/4P3/5N2/PPPP1PPP/RNBQKB1R b KQkq - 1 2'
const nc6='r1bqkbnr/pppp1ppp/2n5/4p3/4P3/5N2/PPPP1PPP/RNBQKB1R w KQkq - 2 3'

test('a solução do livro joga duas respostas e encerra na posição indicada', async ({page, request}) => {
 const imported = await request.post('/api/books/import', {data: {
  title: 'Teste de variante do livro', provenance: 'Teste local', format: 'fen', content: initial,
 }})
 expect(imported.ok()).toBeTruthy()
 const material = await imported.json()
 const candidates = await request.get('/api/books/'+material.id+'/candidates')
 const [candidate] = await candidates.json()
 const published = await request.post('/api/books/candidates/'+candidate.id+'/review', {data: {
  fen: initial, mode: 'author', author_lines: ['e4 e5 Nf3 Nc6'], approved: true,
 }})
 expect(published.ok()).toBeTruthy()
 const {item_id: item} = await published.json()
 await page.goto('/?page=training&exercise='+item)

 const puzzle = page.locator('.puzzle-workspace')
 const board = puzzle.locator('.board')
 await expect(board).toHaveAttribute('aria-label','Tabuleiro '+initial)
 await board.locator('[data-square="e2"]').click()
 await board.locator('[data-square="e4"]').click()
 await expect(board).toHaveAttribute('aria-label','Tabuleiro '+e5)
 await expect(puzzle.getByText('O adversário jogou e5. Sua vez.')).toBeVisible()
 await expect(puzzle.getByRole('button',{name:'Concluir sessão'})).toHaveCount(0)

 await board.locator('[data-square="g1"]').click()
 await board.locator('[data-square="f3"]').click()
 await expect(board).toHaveAttribute('aria-label','Tabuleiro '+nc6)
 await expect(puzzle.getByText('Fim da variante indicada pelo livro.')).toBeVisible()
 await expect(puzzle.getByRole('button',{name:'Concluir sessão'})).toBeVisible()
})

for(const source of ['historical','opening','endgame'])test('navegação e avaliação no treino de '+source,async({page,context})=>{
 let evaluations=0,answers=0
 const state={id:41,item:{id:9,source,kind:'calculation',themes:[],fen:e5,turn:'white',game_id:5,ply:3},fen:e5,answers:[],answer_san:[],start_move_number:2,start_turn:'white',last_move:'e7e5',status:'active',correct:null,hints:0,legal_moves:['g1f3'],mistakes:[],positions:[initial,e4,e5],history:[{uci:'e2e4',san:'e4',move_number:1,color:'white'},{uci:'e7e5',san:'e5',move_number:1,color:'black'}],origin:{white:'Alice',black:'Bob',year:'1999',event:'Training Open'},objective:source==='endgame'?'win':undefined}
 await page.route('**/api/training/items/9/start',r=>r.fulfill({json:state}))
 await page.route('**/api/training/attempts/41/answer',r=>{answers++;return r.fulfill({json:{...state,status:'passed',fen:nf3,answers:['g1f3'],answer_san:['Nf3'],positions:[initial,e4,e5,nf3],correct:1,legal_moves:[],solutions:[['g1f3']],solution_san:[['Nf3']],solution_positions:[[e5,nf3]]}})})
 await page.route('**/api/training/attempts/41/evaluate',r=>{evaluations++;return r.fulfill({json:{fen:nf3,turn:'black',candidates:[{cp:-50,mate:null,pv:[]}]}})})
 await page.goto('/?page=training&exercise=9')
 const puzzle=page.locator('.puzzle-workspace'),board=puzzle.locator('.board')
 await expect(board).toHaveAttribute('aria-label','Tabuleiro '+e5)
 await expect(puzzle.getByRole('button',{name:'1. e4',exact:true})).toBeVisible()
 await expect(puzzle.getByRole('button',{name:'1… e5',exact:true})).toBeVisible()
 await expect(puzzle.getByRole('button',{name:'Barra de avaliação'})).toHaveCount(0)
 await expect(puzzle.getByRole('button',{name:/Ver partida de origem/})).toHaveCount(0)
 await puzzle.getByRole('button',{name:'Lance anterior',exact:true}).click()
 await expect(board).toHaveAttribute('aria-label','Tabuleiro '+e4)
 await expect(board).toHaveAttribute('role','img')
 await page.keyboard.press('ArrowLeft')
 await expect(board).toHaveAttribute('aria-label','Tabuleiro '+initial)
 await expect(puzzle.getByRole('button',{name:'Lance anterior',exact:true})).toBeDisabled()
 await puzzle.getByRole('button',{name:'Próximo lance',exact:true}).click()
 await expect(board).toHaveAttribute('aria-label','Tabuleiro '+e4)
 await puzzle.getByRole('button',{name:'Posição atual',exact:true}).click()
 await board.locator('[data-square="g1"]').click()
 await board.locator('[data-square="f3"]').click()
 await expect(puzzle.getByRole('heading',{name:'✓ Resolvido sem erros'})).toBeVisible()
 expect(answers).toBe(1);expect(evaluations).toBe(0)
 const toggle=puzzle.getByRole('button',{name:'Barra de avaliação'})
 await toggle.click()
 await expect(puzzle.locator('.analysis-eval')).toHaveAttribute('aria-label','Avaliação +0.50')
 await toggle.click()
 await expect(puzzle.locator('.analysis-eval')).toHaveCount(0)
 const popupPromise=context.waitForEvent('page')
 await puzzle.getByRole('button',{name:/Ver partida de origem/}).click()
 const popup=await popupPromise
 await expect.poll(()=>popup.url()).toContain('?game=5&ply=2')
 expect(page.url()).toContain('exercise=9')
 await popup.close()
 await puzzle.getByRole('button',{name:'Nf3',exact:true}).last().click()
 await expect(board).toHaveAttribute('aria-label','Tabuleiro '+e5)
 await puzzle.getByRole('button',{name:'Próximo lance',exact:true}).click()
 await expect(board).toHaveAttribute('aria-label','Tabuleiro '+nf3)
 await puzzle.getByRole('button',{name:'Lance anterior',exact:true}).click()
 await expect(board).toHaveAttribute('aria-label','Tabuleiro '+e5)
})
