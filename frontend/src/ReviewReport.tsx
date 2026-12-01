import type {ReplayMove} from './ReplayComponents'
type Move=ReplayMove&{phase?:string,uci:string,analysis?:{best:{pv:string[]},played:{pv:string[]}},metrics?:{classification:string,win_loss:number,accuracy:number},diagnosis?:{findings:{kind:string,confidence:string}[]},strategy?:{findings:{kind:string}[]}}
type Summary={accuracy:number|null,acpl:number|null,expected_score_loss:number|null,analysed:number}
const fmt=(n:number|null|undefined)=>n==null?'—':n.toFixed(1)
export function reportFor(moves:Move[],color:'white'|'black'){
 const all=moves.filter(m=>m.color===color),evaluated=all.filter(m=>m.metrics&&m.analysis)
 const counts={best:0,good:0,inaccuracy:0,mistake:0,blunder:0}
 for(const m of evaluated){const k=m.metrics!.classification;if(k==='good')counts[m.analysis!.best.pv[0]===m.uci?'best':'good']++;else if(k==='inaccuracy'||k==='mistake'||k==='blunder')counts[k]++}
 const phase=(key:string)=>{const rows=evaluated.filter(m=>m.phase===key);return {n:rows.length,total:all.filter(m=>m.phase===key).length,accuracy:rows.length?rows.reduce((sum,m)=>sum+m.metrics!.accuracy,0)/rows.length:null}}
 return {total:all.length,analysed:evaluated.length,counts,phases:{opening:phase('opening'),middlegame:phase('middlegame'),endgame:phase('endgame')},tactical:evaluated.filter(m=>m.diagnosis?.findings.some(f=>f.confidence==='line_witness'&&(f.kind==='missed'||f.kind==='allowed'))).length,strategic:evaluated.filter(m=>m.strategy?.findings.some(f=>f.kind==='missed')).length}
}
export default function ReviewReport({moves,metrics}:{moves:Move[],metrics:{white:Summary,black:Summary}}){
 const w=reportFor(moves,'white'),b=reportFor(moves,'black')
 return <div className="panel game-report"><h2>Relatório da partida</h2><table><thead><tr><th>Indicador</th><th>Brancas</th><th>Pretas</th></tr></thead><tbody>
 <tr><th>Precisão KTK</th><td>{metrics.white.accuracy==null?'—':fmt(metrics.white.accuracy)+'%'}</td><td>{metrics.black.accuracy==null?'—':fmt(metrics.black.accuracy)+'%'}</td></tr>
 <tr><th>Perda média (cp)</th><td>{fmt(metrics.white.acpl)}</td><td>{fmt(metrics.black.acpl)}</td></tr>
 <tr><th>Lances avaliados</th><td>{w.analysed}/{w.total}</td><td>{b.analysed}/{b.total}</td></tr>
 {([['best','Melhor lance do motor'],['good','Bom'],['inaccuracy','Imprecisão'],['mistake','Erro'],['blunder','Erro grave']] as const).map(([k,l])=><tr key={k}><th>{l}</th><td>{w.analysed?w.counts[k]:'—'}</td><td>{b.analysed?b.counts[k]:'—'}</td></tr>)}
 </tbody></table><h3>Estatísticas avançadas</h3><table><thead><tr><th>Fase</th><th>Brancas</th><th>Pretas</th></tr></thead><tbody>{([['opening','Abertura'],['middlegame','Meio-jogo'],['endgame','Final']] as const).map(([k,l])=><tr key={k}><th>{l}</th>{[w,b].map((r,i)=><td key={i}>{r.phases[k].accuracy==null?'—':fmt(r.phases[k].accuracy)+'%'} <small>({r.phases[k].n}/{r.phases[k].total})</small></td>)}</tr>)}<tr><th>Oportunidades táticas perdidas / permitidas (lances)</th><td>{w.analysed?w.tactical:'—'}</td><td>{b.analysed?b.tactical:'—'}</td></tr><tr><th>Contrastes estratégicos perdidos (lances)</th><td>{w.analysed?w.strategic:'—'}</td><td>{b.analysed?b.strategic:'—'}</td></tr></tbody></table><p className="replay-time-note">Classificações próprias do KTK, não equivalentes às categorias proprietárias de outras plataformas. Contagens de evidências não são notas de habilidade; cobertura parcial não representa toda a partida.</p>{!w.analysed&&!b.analysed&&<p>Solicite análise Stockfish para preencher o relatório.</p>}</div>
}
