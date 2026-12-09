import {expect,test} from '@playwright/test'

test('o treino adaptativo solicita a próxima posição após registrar a tentativa',async({page})=>{
  const requests:string[]=[]
  await page.route('**/api/training/session-items?**',async route=>{
    const query=new URL(route.request().url()).searchParams
    expect(query.get('difficulty')).toBe('hard')
    expect(query.get('limit')).toBe('1')
    const seen=query.get('seen')??''
    requests.push(seen)
    return route.fulfill({json:[{id:seen?2:1}]})
  })
  const fen='7k/8/8/8/8/8/5Q2/6K1 w - - 0 35'
  const position=(id:number)=>({id,item:{id,fen,turn:'white',source:'lichess',themes:['mate']},fen,
    started_at:'2026-10-01T12:00:00Z',status:'active',correct:null,legal_moves:['f2f8'],answers:[],hints:0,history:[],positions:[fen]})
  await page.route('**/api/training/items/*/start',route=>{
    const id=Number(new URL(route.request().url()).pathname.split('/').at(-2))
    return route.fulfill({json:position(id)})
  })
  await page.route('**/api/training/attempts/1/answer',route=>route.fulfill({json:{...position(1),status:'passed',correct:1,answers:['f2f8']}}))
  await page.goto('/?page=training')
  await page.getByLabel('Dificuldade').selectOption('hard')
  await page.getByRole('button',{name:'Iniciar sessão',exact:true}).click()
  const start=page.getByRole('group',{name:'Tabuleiro '+fen})
  await expect(start).toBeVisible()
  await start.locator('[data-square="f2"]').click()
  await start.locator('[data-square="f8"]').click()
  await expect(page.getByRole('heading',{name:/Resolvido/})).toBeVisible()
  expect(requests).toEqual([''])
  await page.getByRole('button',{name:/Próximo exercício/}).click()
  await expect(page.getByText('Exercício 2 / 20',{exact:true})).toBeVisible()
  expect(requests).toEqual(['','1'])
})

test('os novos temas aparecem no acervo estratégico e nas técnicas de finais',async({page})=>{
  await page.goto('/?page=training&view=themes')
  const acervo=page.getByLabel('Tema da posição')
  await expect(acervo.locator('option[value="alekhine_gun"]')).toHaveText('Canhão de Alekhine')
  await expect(acervo.locator('option[value="positional_exchange_sac"]')).toHaveText('Sacrifício posicional de qualidade')
  await acervo.selectOption('opposition')
  await expect(acervo).toHaveValue('opposition')
  await page.goto('/?page=endgames&view=models&topic=lucena')
  await expect(page.getByRole('button',{name:'Técnicas de finais',exact:true})).toHaveAttribute('aria-pressed','true')
  await expect(page.getByLabel('Tema da posição')).toHaveValue('lucena')
})
