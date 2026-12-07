import {expect,it} from 'vitest'
import {editModelLineUrl,modelLineUrl,variantGroups} from './OpeningModelGames'

it('groups Caro-Kann Advance variations at the shared fork in the move order',()=>{
 const advance=['e2e4','c7c6','d2d4','d7d5','e4e5']
 const lines=[
  {name:'Avanço — 3...Bf5',path:[...advance,'c8f5','g1f3']},
  {name:'Avanço — 3...c5',path:[...advance,'c6c5','d4c5']},
  {name:'Troca',path:[...advance.slice(0,4),'e4d5']},
 ]
 expect(variantGroups(lines)[0]).toEqual({name:'Variante do Avanço',path:advance})
 const href=modelLineUrl('caro-kann','Caro-Kann','Variante do Avanço',[...advance,'c8f5'],['e4','c6','d4','d5','e5','Bf5'])
 const query=new URLSearchParams(href)
 expect(query.get('path')).toBe([...advance,'c8f5'].join(' '))
 expect(query.get('line')).toContain('3. e5 Bf5')
 expect(new URLSearchParams(editModelLineUrl(href)).get('path')).toBe(query.get('path'))
})
