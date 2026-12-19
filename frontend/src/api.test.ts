import {afterEach,describe,expect,it,vi} from 'vitest'
import {api} from './api'

afterEach(()=>vi.unstubAllGlobals())

describe('api',()=>{
 it('uses the text from a FastAPI HTTP error',async()=>{
  const detail='Motor ocupado com análise em lote. Pause a fila ou tente novamente.'
  vi.stubGlobal('fetch',vi.fn().mockResolvedValue(Response.json({detail},{status:409})))
  await expect(api('/explore/evaluate')).rejects.toThrow(new Error(detail))
 })

 it.each(['Falha temporária','{"detail":[{"msg":"Campo obrigatório"}]}','{"detail":'])(
  'preserves the response body for other HTTP errors (%s)',async body=>{
   vi.stubGlobal('fetch',vi.fn().mockResolvedValue(new Response(body,{status:422})))
   await expect(api('/games')).rejects.toThrow(new Error(body))
  }
 )

 it('preserves the success payload including error flags',async()=>{
  const result={detail:'Mensagem de sucesso',errors:[{error:'PGN inválido'}],added:1}
  vi.stubGlobal('fetch',vi.fn().mockResolvedValue(Response.json(result)))
  await expect(api('/import/pgn')).resolves.toEqual(result)
 })

 it('propagates the original AbortError',async()=>{
  const controller=new AbortController()
  controller.abort()
  const fetchMock=vi.fn().mockRejectedValue(controller.signal.reason)
  vi.stubGlobal('fetch',fetchMock)
  await expect(api('/games',{signal:controller.signal})).rejects.toBe(controller.signal.reason)
  expect(fetchMock).toHaveBeenCalledWith('/api/games',expect.objectContaining({signal:controller.signal}))
 })
})
