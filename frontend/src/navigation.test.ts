import {describe,it,expect} from 'vitest'
import {canonicalSearch,gameLinkWithOrigin,reviewReturn} from './navigation'

describe('retorno da revisão',()=>{
 it('preserva a origem de uma partida aberta durante o treino de finais',()=>{
  const href=gameLinkWithOrigin('?game=12&ply=4','?page=endgames','endgames','http://localhost/')!
  expect(reviewReturn(new URL(href,'http://localhost/').search)).toEqual({search:'?page=endgames',label:'Finais'})
 })
 it('preserva a sessão do treinador e recusa destino externo ou outra partida',()=>{
  expect(reviewReturn('?return_to='+encodeURIComponent('?coach=9'))).toEqual({search:'?coach=9',label:'Treinador'})
  expect(reviewReturn('?return_to=https%3A%2F%2Fexample.org')).toBeNull()
  expect(reviewReturn('?return_to=%3Fgame%3D7')).toBeNull()
 })
 it('mantém os retornos históricos e não altera links externos',()=>{
  expect(gameLinkWithOrigin('?game=1&from=historical','?page=historical','historical','http://localhost/')).toBeNull()
  expect(gameLinkWithOrigin('https://example.org/?game=1','?page=endgames','endgames','http://localhost/')).toBeNull()
 })
})

describe('navegação de treino e estudo',()=>{
 it('remapeia atalhos antigos mantendo a posição e o recorte',()=>{
  expect(canonicalSearch('?page=training&view=middlegame')).toBe('?page=training&phase=middlegame')
  expect(canonicalSearch('?page=training&view=themes&topic=fork&color=white')).toBe('?page=models&topic=fork&color=white')
  expect(canonicalSearch('?page=training&view=stats')).toBe('?page=dashboard&view=training')
  expect(canonicalSearch('?page=repertoire&view=lines&family=sicilian&path=e2e4')).toBe('?page=repertoire&family=sicilian&path=e2e4')
  expect(reviewReturn('?return_to='+encodeURIComponent('?page=training&view=models&topic=pin&selected=12'))).toEqual({
   search:'?page=models&topic=pin&selected=12&phase=middlegame',label:'Partidas modelo',
  })
 })
 it('mantém os links diretos para exercícios vinculados',()=>{
  expect(canonicalSearch('?page=training&view=stats&exercise=15&cycle=3')).toBe('?page=training&view=stats&exercise=15&cycle=3')
 })
})
