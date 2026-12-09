import {expect,test} from '@playwright/test'

const match={theme:'mate',phase:'middlegame',speed:'rapid'}
const competence={...match,opportunities:4,failures:3,successes:1,failure_rate:.75,interval:[.3,.95],confidence:'limited',examples:[]}
const base={strengths:[],weaknesses:[],phases:[],changes:[]}
const periods=[
  {start:'2024-01-01',end:'2024-01-31',partial:false},
  {start:'2024-02-01',end:'2024-02-29',partial:false},
  {start:'2024-03-01',end:'2024-03-16',partial:true},
]
const own={...match,perspective:'own',points:[{period:0,correct:1,incorrect:2},{period:2,correct:0,incorrect:1}]}
const opponents={...match,perspective:'opponent',points:[{period:0,correct:1,incorrect:0},{period:2,correct:1,incorrect:2}]}

test('a mesma seleção mostra a taxa do jogador avaliado e mantém lacunas sem dados',async({page})=>{
  await page.route('**/api/coach/report?**',route=>route.fulfill({json:{
    ...base,coverage:{personal_games:2,analysed_games:2,own_plies:4,analysed_plies:4,witnessed_plies:4},
    competencies:[competence],transfer:[],error_groups:[],
    opponents:{...base,competencies:[{...competence,successes:2,failures:2,failure_rate:.5}]},
  }}))
  await page.route('**/api/coach/timeline?**',route=>route.fulfill({json:{periods,series:[opponents,own]}}))
  await page.goto('/?page=coach')
  await page.getByText('Ver diagnóstico e evolução',{exact:true}).click()
  const result=page.getByRole('row').filter({hasText:'Mate · Meio-jogo · Rápido'})
  await expect(result).toContainText('1 acerto em 4')
  await expect(result).toContainText('25%')
  await expect(result.locator('.results-meter > span')).toHaveAttribute('style','width: 25%;')
  await expect(result.locator('.performance-correct')).toHaveCSS('color','rgb(155, 212, 130)')
  await expect(result.locator('.performance-incorrect')).toHaveCSS('color','rgb(244, 155, 147)')

  await page.getByText('Evolução por período',{exact:true}).click()
  const chart=page.locator('.performance-timeline')
  await expect(chart.locator('svg')).toHaveCount(0)
  await chart.getByRole('button',{name:'Gerar gráfico',exact:true}).click()
  await expect(chart.getByRole('img',{name:'Gráfico de evolução da taxa de acertos'})).toBeVisible()
  await expect(chart.locator('.performance-rate-point')).toHaveCount(2)
  await expect(chart.locator('.performance-rate-line')).toHaveCount(0)
  await expect(chart).toContainText('Variação de -33,3 p.p.')
  await page.getByRole('group',{name:'Perspectiva das estatísticas'}).getByRole('button',{name:'Adversários',exact:true}).click()
  await expect(result).toContainText('2 acertos em 4')
  await expect(result).toContainText('50%')
  await expect(chart).toContainText('Variação de -66,7 p.p.')
  await chart.getByRole('button',{name:'Contagem de acertos e falhas'}).click()
  await expect(chart.getByRole('img',{name:'Gráfico de contagem de acertos e falhas'})).toBeVisible()
  await chart.getByLabel('Período em destaque').selectOption('2024-02-01')
  await expect(chart).toContainText('Sem observações no período.')
})

test('treino solicita os cinco agrupamentos preservando a origem dos exercícios',async({page})=>{
  await page.route('**/api/training/performance?**',route=>route.fulfill({json:{attempts:0,correct:0,incorrect:0,unique_items:0,repeat:0}}))
  await page.route('**/api/training/performance/timeline?**',route=>route.fulfill({json:{periods,series:[own]}}))
  await page.goto('/?page=training&view=stats')
  await page.getByLabel('Origem dos exercícios',{exact:true}).selectOption('personal')
  await expect(page.locator('.stat strong.performance-correct')).toHaveCSS('color','rgb(155, 212, 130)')
  await expect(page.locator('.stat strong.performance-incorrect')).toHaveCSS('color','rgb(244, 155, 147)')
  await page.getByText('Evolução por período',{exact:true}).click()
  const chart=page.locator('.performance-timeline')
  await chart.getByRole('button',{name:'Gerar gráfico',exact:true}).click()
  await expect(chart.getByRole('img',{name:'Gráfico de evolução da taxa de acertos'})).toBeVisible()
  for(const interval of ['day','week','semester','year','month']){
    const request=page.waitForRequest(req=>{
      const url=new URL(req.url())
      return url.pathname==='/api/training/performance/timeline'&&url.searchParams.get('interval')===interval
    })
    await chart.getByLabel('Agrupar por').selectOption(interval)
    await chart.getByRole('button',{name:'Gerar gráfico',exact:true}).click()
    expect(new URL((await request).url()).searchParams.get('source')).toBe('personal')
    await expect(chart.getByRole('img',{name:'Gráfico de evolução da taxa de acertos'})).toBeVisible()
  }
})
