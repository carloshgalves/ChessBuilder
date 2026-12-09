import {afterEach,expect,it,vi} from 'vitest'
import {fetchOpeningModelGames} from './OpeningModelGames'

afterEach(()=>vi.unstubAllGlobals())

it('searches the selected line position across the database with pagination',async()=>{
 const games=Array.from({length:4},(_,i)=>({id:i+1,white:'Jogador',black:'Oponente',result:'1-0',played_at:null,at_ply:8}))
 const fetchMock=vi.fn().mockResolvedValueOnce({ok:true,json:async()=>({fen:'position fen'})}).mockResolvedValueOnce({ok:true,json:async()=>({total:54,games})})
 vi.stubGlobal('fetch',fetchMock)
 const result=await fetchOpeningModelGames(['e2e4','e7e5'],50)
 expect(JSON.parse(fetchMock.mock.calls[0][1].body)).toEqual({path:['e2e4','e7e5']})
 const query=new URL(fetchMock.mock.calls[1][0],'http://localhost').searchParams
 expect(Object.fromEntries(query)).toEqual({fen:'position fen',scope:'all',qualified:'true',limit:'50',offset:'50'})
 expect(result.games).toHaveLength(4)
 expect(result.total).toBe(54)
})
