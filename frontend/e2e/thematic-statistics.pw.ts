import {expect,test} from '@playwright/test'

test('treino revê tentativas sem abrir uma nova sessão e compartilha os temas do acervo', async ({page})=>{
  const positions=Array.from({length:4},(_,i)=>({
    attempt_id:i+1,item_id:i+1,correct:i===1,finished_at:'2026-10-01T12:00:00Z',hints:0,source:'personal',
  }))
  await page.route('**/api/training/performance?**',route=>{
    expect(new URL(route.request().url()).searchParams.get('include_positions')).toBe('true')
    return route.fulfill({json:{attempts:4,correct:1,incorrect:3,unique_items:4,repeat:3,
      contexts:[{theme:'mate',phase:'middlegame',speed:'rapid',attempts:4,correct:1,incorrect:3,unique_items:4,positions}],
    }})
  })
  await page.route('**/api/training/attempts/*',route=>{
    expect(route.request().method()).toBe('GET')
    return route.fulfill({json:{item:{fen:'7k/8/8/8/8/8/5Q2/6K1 w - - 0 35',turn:'white'},
      answer_san:['Qf8#'],solution_san:[['Qf8#']],title:'Mate de teste'}})
  })
  await page.goto('/?page=training')
  const exerciseThemes=page.getByLabel('Tema do exercício')
  await expect(exerciseThemes.locator('option[value="interference"]')).toHaveCount(1)
  await expect(exerciseThemes.locator('option[value="back_rank_mate"]')).toHaveCount(1)
  const menu=page.getByRole('navigation',{name:'Navegação principal'})
  await menu.getByRole('button',{name:'Partidas modelo',exact:true}).click()
  const gameThemes=page.getByLabel('Tema da posição')
  await expect(gameThemes.locator('option[value="interference"]')).toHaveCount(1)
  await expect(gameThemes.locator('option[value="back_rank_mate"]')).toHaveCount(1)

  await menu.getByRole('button',{name:'Visão geral',exact:true}).click()
  await page.getByRole('link',{name:'Desempenho de treino'}).click()
  const row=page.getByRole('row').filter({hasText:'Mate · Meio-jogo · Rápido'})
  await row.getByRole('button',{name:'Ver exercícios'}).click()
  const dialog=page.getByRole('dialog',{name:'Mate · Meio-jogo · Rápido'})
  const list=dialog.getByRole('list',{name:'Tentativas do recorte'})
  await expect(list.getByRole('button',{name:/Falha/})).toHaveCount(3)
  await expect(list.getByRole('button',{name:/Acerto/})).toHaveCount(1)
  const review=page.waitForRequest(req=>req.url().endsWith('/api/training/attempts/2'))
  await list.getByRole('button',{name:/Acerto/}).click()
  await review
  await expect(dialog.getByRole('heading',{name:'Acerto · Mate de teste'})).toBeVisible()
  await expect(dialog).toContainText('Qf8#')
})

test('diagnóstico mostra quem errou e abre o lance com a resposta jogada', async ({page})=>{
  const recorded={game_id:3,ply:10,move_number:5,san:'Nf6',color:'black',opponent:'Bob',cp_loss:null,failed:true,
    response:{ply:11,san:'Qxf7#'},outcome:'punished'}
  const group={theme:'mate',phase:'middlegame',speed:'rapid',punished:1,unpunished:0,unknown:0,positions:[recorded]}
  await page.route('**/api/coach/report?**',route=>{
    expect(new URL(route.request().url()).searchParams.get('include_practice')).toBe('false')
    return route.fulfill({json:{coverage:{personal_games:1,analysed_games:1,own_plies:1,analysed_plies:1,witnessed_plies:1},
      competencies:[],strengths:[],weaknesses:[],phases:[],changes:[],transfer:[],error_groups:[
        {...group,role:'own'}, {...group,role:'opponent',punished:0,unpunished:1,positions:[{...recorded,game_id:4,outcome:'unpunished',response:{ply:11,san:'Qh4'}}]},
      ],
    }})
  })
  await page.route('**/api/explore/position',route=>route.fulfill({json:{fen:'7k/8/8/8/8/8/5Q2/6K1 b - - 0 5'}}))
  await page.goto('/?page=coach')
  await page.getByText('Ver diagnóstico e evolução',{exact:true}).click()
  await expect(page.getByRole('table',{name:'Meus erros',exact:true})).toContainText('100%')
  await page.getByRole('group',{name:'Perspectiva das estatísticas'}).getByRole('button',{name:'Adversários',exact:true}).click()
  await page.getByRole('table',{name:'Erros dos adversários',exact:true}).getByRole('button',{name:'Ver nas suas partidas'}).click()
  const dialog=page.getByRole('dialog',{name:'Erros dos adversários · Mate · Meio-jogo · Rápido'})
  await expect(dialog).toContainText('1 não punido')
  await expect(dialog).toContainText('Qh4')
  await expect(dialog.getByRole('link',{name:/Rever lance/})).toHaveAttribute('href','?game=4&ply=10&perspective=black')
})
