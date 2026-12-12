import {afterEach,expect,it,vi} from 'vitest'
import {api} from './api'

afterEach(()=>vi.unstubAllGlobals())

it.each([
  async()=>new Response('{"detail":"INTERNAL_MARKER"}',{status:500}),
  async()=>new Response('{"code":"INTERNAL_MARKER","detail":"INTERNAL_MARKER"}',{status:422}),
  async()=>new Response('INTERNAL_MARKER'),
  async()=>{throw new TypeError('INTERNAL_MARKER')},
])('apresenta uma orientação segura ao falhar',async fetch=>{
  vi.stubGlobal('fetch',fetch)
  const message=await api('/dashboard').catch(String)
  expect(message).toMatch(/tente novamente/i)
  expect(message).not.toMatch(/INTERNAL_MARKER|Error|JSON/i)
})
