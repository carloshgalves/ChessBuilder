import {describe,it,expect} from 'vitest'
import {gameLinkWithOrigin,reviewReturn} from './navigation'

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
