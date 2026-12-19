import {createElement} from 'react'
import {renderToStaticMarkup} from 'react-dom/server'
import {expect,it} from 'vitest'
import {ModelExample} from './ThematicGames'

// Minimal response fixture for the Smyslov–Stahlberg disclosure at 55. Ke4.
const example={label:'Avanço do rei',ply:108,fen:'8/8/4k3/8/8/3K4/8/8 w - - 0 55',next_uci:'d3e4',next_san:'Ke4'}
const props={example,color:'white' as const,position:example,displayedMove:example.next_uci,arrow:false}
const render=(overrides:Partial<typeof props>={})=>renderToStaticMarkup(createElement(ModelExample,{...props,...overrides}))

it('omits the active hidden move from the markup while keeping example metadata',()=>{
 expect(render()).toContain('Avanço do rei · 55.')
 expect(render()).not.toContain('Ke4')
 expect(render({arrow:true})).toContain('55. Ke4')
})

it('keeps examples from a different ply or with a different move',()=>{
 expect(render({position:{...example,ply:106}})).toContain('55. Ke4')
 expect(render({displayedMove:'d3c3'})).toContain('55. Ke4')
})
