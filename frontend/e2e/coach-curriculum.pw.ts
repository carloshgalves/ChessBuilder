import {test,expect} from '@playwright/test'

test('disponibilidade persiste, respeita descanso e prepara treino na plataforma',async({page,request})=>{
 const errors:string[]=[]
 page.on('pageerror',e=>errors.push(e.message))
 const initial=await request.put('/api/coach/preferences',{data:{mode:'daily',daily_minutes:20,weekdays:[20,20,20,20,20,20,20],timezone:'America/Sao_Paulo',level:'intermediate',speed:'rapid',recent_games:20}})
 expect(initial.ok()).toBeTruthy()
 const {today}=await (await request.get('/api/coach/curriculum')).json()
 const weekday=(new Date(today+'T12:00:00Z').getUTCDay()+6)%7
 const names=['Segunda-feira','Terça-feira','Quarta-feira','Quinta-feira','Sexta-feira','Sábado','Domingo']
 await request.post('/api/training/puzzles/import',{data:{csv_text:'PuzzleId,FEN,Moves,Rating,Themes\ncurriculum-e2e,rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1,e2e4 e7e5,1500,fork\n'}})
 await page.goto('/?page=coach')
 const curriculum=page.getByRole('region',{name:'Plano adaptativo'})
 await curriculum.getByLabel('Distribuição do tempo').selectOption('custom')
 for(const name of names)await curriculum.getByLabel(name,{exact:true}).fill('0')
 await curriculum.getByLabel(names[weekday],{exact:true}).fill('15')
 await curriculum.getByLabel('Nível de estudo').selectOption('advanced')
 await curriculum.getByLabel('Partidas para o ciclo').selectOption('both')
 await curriculum.getByRole('button',{name:'Salvar disponibilidade'}).click()
 await expect(curriculum.getByText('Disponibilidade salva. Plano recalculado.')).toBeVisible()
 await expect(curriculum.locator('.coach-calendar > li')).toHaveCount(7)
 await expect(curriculum.locator('.coach-rest')).toHaveCount(6)
 await curriculum.getByLabel('Visualizar ciclo').selectOption('4')
 await expect(curriculum.locator('.coach-calendar > li')).toHaveCount(28)
 await expect(curriculum.locator('.coach-rest')).toHaveCount(24)
 await page.reload()
 await expect(curriculum.getByLabel(names[weekday],{exact:true})).toHaveValue('15')
 await expect(curriculum.getByLabel('Nível de estudo')).toHaveValue('advanced')
 await curriculum.getByRole('button',{name:'Preparar treino de hoje'}).click()
 await expect(page.getByRole('button',{name:'Iniciar treino',exact:true})).toBeEnabled()
 await page.getByRole('button',{name:'Iniciar treino',exact:true}).click()
 await expect(page.locator('.puzzle-workspace')).toBeVisible()
 expect(errors).toEqual([])
})

test('dia de descanso e tela estreita preservam controles',async({page,request})=>{
 await request.put('/api/coach/preferences',{data:{mode:'daily',daily_minutes:0,weekdays:[20,20,20,20,20,20,20],timezone:'America/Sao_Paulo',level:'beginner',speed:'rapid',recent_games:20}})
 await page.setViewportSize({width:390,height:844})
 await page.goto('/?page=coach')
 const curriculum=page.getByRole('region',{name:'Plano adaptativo'})
 await expect(curriculum.locator('.coach-rest')).toHaveCount(7)
 await expect(curriculum.getByRole('button',{name:'Preparar treino de hoje'})).toHaveCount(0)
 expect(await page.evaluate(()=>document.documentElement.scrollWidth>innerWidth+1)).toBe(false)
})
