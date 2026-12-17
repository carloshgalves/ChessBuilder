import type {ReplayMove} from './ReplayComponents'
type Move=ReplayMove&{phase?:string,uci:string,analysis?:{best:{pv:string[],mate?:number|null},played:{pv:string[],mate?:number|null}},metrics?:{classification:string,win_loss:number,accuracy:number},diagnosis?:{findings:{kind:string,confidence:string}[]},strategy?:{findings:{kind:string}[]}}
export type Summary={accuracy:number|null,accuracy_n:number,acpl:number|null,acpl_n:number,expected_score_loss:number|null,expected_score_loss_n:number,analysed:number,total:number}
// Provisional KTK index: anchored to recorded rating when available, not a FIDE or Chess.com rating.
export function performanceRating(accuracy:number|null,n:number,total:number,anchor:number|null|undefined,min=5){if(accuracy==null||n<min||!total||n/total<.8)return null;const base=anchor!=null&&anchor>0?anchor:1600;const expected=Math.max(55,Math.min(95,75+(base-1600)/80));const delta=40*(accuracy-expected);return Math.round(Math.max(100,Math.min(3200,base+delta*n/(n+5)))/25)*25}
export function overallPerformance(moves:Move[],color:'white'|'black',summary:Summary,anchor:number|null|undefined){const rows=moves.filter(m=>m.color===color);const evaluated=rows.filter(m=>m.metrics&&m.analysis&&Number.isFinite(m.metrics.accuracy));const accuracy=summary.accuracy??(evaluated.length?evaluated.reduce((a,m)=>a+m.metrics!.accuracy,0)/evaluated.length:null);return performanceRating(accuracy,evaluated.length,rows.length,anchor)}
const fmt=(n:number|null|undefined)=>n==null?'—':n.toFixed(1)
export function reportFor(moves:Move[],color:'white'|'black'){
 const all=moves.filter(m=>m.color===color),evaluated=all.filter(m=>m.metrics&&m.analysis)
 const counts={best:0,good:0,inaccuracy:0,mistake:0,blunder:0}
 for(const m of evaluated){const k=m.metrics!.classification;if(k==='good')counts[m.analysis!.best.pv[0]===m.uci?'best':'good']++;else if(k==='inaccuracy'||k==='mistake'||k==='blunder')counts[k]++}
 const phase=(key:string)=>{const rows=evaluated.filter(m=>m.phase===key);return {n:rows.length,total:all.filter(m=>m.phase===key).length,accuracy:rows.length?rows.reduce((sum,m)=>sum+m.metrics!.accuracy,0)/rows.length:null}}
 return {total:all.length,analysed:evaluated.length,counts,phases:{opening:phase('opening'),middlegame:phase('middlegame'),endgame:phase('endgame')},tactical:evaluated.filter(m=>m.diagnosis?.findings.some(f=>f.confidence==='line_witness'&&(f.kind==='missed'||f.kind==='allowed'))).length,strategic:evaluated.filter(m=>m.strategy?.findings.some(f=>f.kind==='missed')).length}
}
export default function ReviewReport({moves,metrics,ratings,onJump}:{onJump:(ply:number)=>void,moves:Move[],metrics:{white:Summary,black:Summary},ratings?:{white:number|null,black:number|null}}){
 const w=reportFor(moves,'white'),b=reportFor(moves,'black')
 const estimate=(r:ReturnType<typeof reportFor>,color:'white'|'black',key?:'opening'|'middlegame'|'endgame')=>key?performanceRating(r.phases[key].accuracy,r.phases[key].n,r.phases[key].total,ratings?.[color],3):overallPerformance(moves,color,metrics[color],ratings?.[color]);
 const ratingText=(value:number|null)=>value==null?'—':String(value)
 return <div className="panel game-report"><h2>Relatório da partida</h2><table><thead><tr><th>Indicador</th><th>Brancas</th><th>Pretas</th></tr></thead><tbody>
 <tr><th>Rating de desempenho da partida inteira</th><td><strong>{ratingText(estimate(w,'white'))}</strong></td><td><strong>{ratingText(estimate(b,'black'))}</strong></td></tr>
 {([['accuracy','Precisão KTK'],['acpl','Perda média (cp)'],['expected_score_loss','Perda esperada (pontos, WDL)']] as const).map(([field,label])=>
   <tr key={field}><th>{label}</th>{[metrics.white,metrics.black].map((s,i)=>
     <td key={i}>{s[field]==null?'—':s[field].toFixed(field==='expected_score_loss'?2:1)+(field==='accuracy'?'%':'')} <small>({s[`${field}_n` as const]}/{s.total})</small></td>)}</tr>)}
 <tr><th>Avaliações de mate</th>{(['white','black'] as const).map(color=>{
   const mates=moves.filter(m=>m.color===color&&m.metrics&&(m.analysis?.best.mate!=null||m.analysis?.played.mate!=null))
   return <td key={color}>{mates.length?mates.map(m=>
     <button key={m.ply} onClick={()=>onJump(m.ply)}>{m.move_number}{color==='white'?'.':'…'} {m.san} · {m.analysis?.played.mate==null?'mate na melhor linha':m.analysis.played.mate>0?'mate a favor':'mate contra'}</button>):'—'}</td>
 })}</tr>
 <tr><th>Lances avaliados</th><td>{w.analysed}/{w.total}</td><td>{b.analysed}/{b.total}</td></tr>
 {([['best','Melhor lance do motor'],['good','Bom'],['inaccuracy','Imprecisão'],['mistake','Erro'],['blunder','Erro grave']] as const).map(([k,l])=><tr key={k}><th>{l}</th><td>{w.analysed?w.counts[k]:'—'}</td><td>{b.analysed?b.counts[k]:'—'}</td></tr>)}
 </tbody></table><h3>Estatísticas avançadas</h3><table><thead><tr><th>Fase</th><th>Brancas</th><th>Pretas</th></tr></thead><tbody>{([['opening','Abertura'],['middlegame','Meio-jogo'],['endgame','Final']] as const).map(([k,l])=><tr key={k}><th>{l}</th>{[w,b].map((r,i)=><td key={i}><strong>{ratingText(estimate(r,i===0?'white':'black',k))}</strong><br/>{r.phases[k].accuracy==null?'—':fmt(r.phases[k].accuracy)+'%'} <small>({r.phases[k].n}/{r.phases[k].total})</small></td>)}</tr>)}<tr><th>Oportunidades táticas perdidas / permitidas (lances)</th><td>{w.analysed?w.tactical:'—'}</td><td>{b.analysed?b.tactical:'—'}</td></tr><tr><th>Contrastes estratégicos perdidos (lances)</th><td>{w.analysed?w.strategic:'—'}</td><td>{b.analysed?b.strategic:'—'}</td></tr></tbody></table><p className="replay-time-note">Rating de desempenho KTK: estimativa heurística provisória baseada na precisão, no rating registrado (ou referência neutra de 1600) e no tamanho da amostra. Mínimo de 5 lances por partida, 3 por fase e 80% de cobertura. Não é Elo oficial nem reproduz o cálculo do Chess.com. Classificações próprias do KTK, não equivalentes às categorias proprietárias de outras plataformas. Contagens de evidências não são notas de habilidade; cobertura parcial não representa toda a partida.</p>{!w.analysed&&!b.analysed&&<p>Solicite análise Stockfish para preencher o relatório.</p>}</div>
}
