import {useEffect,useState} from 'react'
import {api} from './api'
import {phaseLabel,speedLabel} from './studyThemes'
import './performance-timeline.css'

type Perspective='own'|'opponent'
type Point={period:number,correct:number,incorrect:number}
type Period={start:string,end:string,partial:boolean}
type Series={perspective:Perspective,theme:string,phase:string,speed:string,points:Point[]}
type Timeline={periods:Period[],series:Series[]}
type Interval='day'|'week'|'month'|'semester'|'year'
const intervals:Record<Interval,string>={day:'Diário',week:'Semanal',month:'Mensal',semester:'Semestral',year:'Anual'}
const percentFormat=new Intl.NumberFormat('pt-BR',{style:'percent',maximumFractionDigits:1})
const deltaFormat=new Intl.NumberFormat('pt-BR',{signDisplay:'exceptZero',maximumFractionDigits:1})
const success=(p:Point)=>p.correct/(p.correct+p.incorrect)
const dateOnly=(value:string)=>new Date(value+'T00:00:00Z')
const formatDate=(value:string,options:Intl.DateTimeFormatOptions)=>dateOnly(value).toLocaleDateString('pt-BR',{timeZone:'UTC',...options})
const shortDate=(value:string)=>formatDate(value,{day:'2-digit',month:'2-digit'})
const themeKey=(s:Pick<Series,'theme'|'phase'|'speed'>)=>JSON.stringify([s.theme,s.phase,s.speed])
const sampleSize=(s:Series)=>s.points.reduce((sum,p)=>sum+p.correct+p.incorrect,0)
const today=()=>{
  const now=new Date()
  return [now.getFullYear(),now.getMonth()+1,now.getDate()].map((n,i)=>String(n).padStart(i?2:4,'0')).join('-')
}

export function ResultsBar({correct,incorrect}: {correct:number,incorrect:number}){
  const total=correct+incorrect
  if(!total)return <span>Sem dados</span>
  const share=correct/total
  return <div className="results-ratio">
    <span><strong className="performance-correct">{correct}</strong> {correct===1?'acerto':'acertos'} em {total}</span>
    <div className="results-meter" aria-hidden="true"><span style={{width:100*share+'%'}}/></div>
    <span className="results-caption"><span className="performance-incorrect">{incorrect} {incorrect===1?'falha':'falhas'}</span> · {percentFormat.format(share)}</span>
  </div>
}

function periodName(period:Period,interval:Interval,short=false){
  const {start,end}=period
  if(interval==='year')return start.slice(0,4)
  if(interval==='semester')return (start.slice(5,7)==='01'?'1º':'2º')+' sem. '+start.slice(0,4)
  if(interval==='month')return formatDate(start,{month:'short',year:short?'2-digit':'numeric'})
  if(interval==='week')return short ? shortDate(start) : formatDate(start,{dateStyle:'short'})+' a '+formatDate(end,{dateStyle:'short'})
  return short ? shortDate(start) : formatDate(start,{dateStyle:'short'})
}

function PeriodChart({periods,points,interval,mode,active}: {
  periods:Period[],points:Map<number,Point>,interval:Interval,mode:'rate'|'count',active:number
}){
  const left=56,right=680,top=16,bottom=174
  const step=(right-left)/periods.length
  const x=(i:number)=>left+step*(i+.5)
  const maxCount=Math.max(1,...[...points.values()].map(p=>p.correct+p.incorrect))
  const tickStep=Math.ceil(maxCount/4)
  const ticks=mode==='rate'?[0,.25,.5,.75,1]:Array.from({length:5},(_,i)=>i*tickStep)
  const y=(n:number)=>bottom-(bottom-top)*n/(mode==='rate'?1:4*tickStep)
  const labelEvery=Math.ceil(periods.length/6)
  const barWidth=Math.min(34,step*.7)
  const tooltip=(p:Point,i:number)=>periodName(periods[i],interval)+' · '+p.correct+' de '+(p.correct+p.incorrect)+' acertos · '+p.incorrect+' falhas'
  return <div className="performance-plot">
    <svg viewBox="0 0 720 204" role="img" aria-label={mode==='rate'?'Gráfico de evolução da taxa de acertos':'Gráfico de contagem de acertos e falhas'}>
      <rect className="performance-active-period" x={left+step*active} y={top} width={step} height={bottom-top}/>
      {ticks.map(tick=><g key={tick} className="performance-axis">
        <line x1={left} y1={y(tick)} x2={right} y2={y(tick)}/>
        <text x={left-8} y={y(tick)} textAnchor="end" dominantBaseline="middle">{mode==='rate'?percentFormat.format(tick):tick}</text>
      </g>)}
      {periods.map((period,i)=>{
        const point=points.get(i),previous=points.get(i-1)
        const name=periodName(period,interval,true)
        return <g key={period.start}>
          {(i%labelEvery===0||i===periods.length-1&&i%labelEvery>1)&&<text className="performance-axis" x={x(i)} y={bottom+17} textAnchor="middle">{name}{period.partial?'*':''}</text>}
          {point&&mode==='rate'&&<>
            {previous&&<line className="performance-rate-line" x1={x(i-1)} y1={y(success(previous))} x2={x(i)} y2={y(success(point))}/>}
            <circle className="performance-rate-point" cx={x(i)} cy={y(success(point))} r={i===active?5:3.5}><title>{tooltip(point,i)}</title></circle>
          </>}
          {point&&mode==='count'&&<g>
            <title>{tooltip(point,i)}</title>
            <rect className="performance-count-correct" x={x(i)-barWidth/2} y={y(point.correct)} width={barWidth} height={bottom-y(point.correct)}/>
            <rect className="performance-count-incorrect" x={x(i)-barWidth/2} y={y(point.correct+point.incorrect)} width={barWidth} height={y(point.correct)-y(point.correct+point.incorrect)}/>
          </g>}
        </g>
      })}
    </svg>
  </div>
}

function TimelineContent({endpoint,filter,perspective,label}: {
  endpoint:string,filter?:string,perspective:Perspective,label:(value:string)=>string
}){
  const [interval,setInterval]=useState<Interval>('month'),[count,setCount]=useState(12),[end,setEnd]=useState(today)
  const [request,setRequest]=useState<{interval:Interval,count:number,end:string}>()
  const [data,setData]=useState<Timeline>(),[error,setError]=useState(''),[theme,setTheme]=useState('')
  const [display,setDisplay]=useState<'rate'|'count'>('rate'),[selectedPeriod,setSelectedPeriod]=useState('')
  useEffect(()=>{
    if(!request)return
    const controller=new AbortController()
    const query=new URLSearchParams(filter)
    query.set('interval',request.interval);query.set('periods',String(request.count))
    query.set('tz',Intl.DateTimeFormat().resolvedOptions().timeZone||'UTC')
    if(request.end)query.set('end',request.end)
    setData(undefined);setError('');setSelectedPeriod('')
    void api<Timeline>(endpoint+'?'+query,{signal:controller.signal}).then(next=>{
      if(!controller.signal.aborted)setData(next)
    }).catch(e=>{if(!controller.signal.aborted)setError(String(e))})
    return ()=>controller.abort()
  },[endpoint,filter,request])

  const options=new Map<string,Series>()
  for(const series of data?.series??[])options.set(themeKey(series),series)
  const mainSeries=data?.series.filter(x=>x.perspective==='own').sort((a,b)=>sampleSize(b)-sampleSize(a))[0]
  const themeValue=theme||(mainSeries?themeKey(mainSeries):options.keys().next().value)||''
  const describe=([key,phase,speed]:string[])=>[label(key),phaseLabel(phase),speedLabel(speed)].join(' · ')
  const series=data?.series.find(s=>s.perspective===perspective&&themeKey(s)===themeValue)
  const points=new Map(series?.points.map(p=>[p.period,p]))
  const chartPeriods=data?.periods??[]
  const selectedIndex=chartPeriods.findIndex(p=>p.start===selectedPeriod)
  const active=selectedIndex>=0?selectedIndex:series?.points.at(-1)?.period??chartPeriods.length-1
  const current=points.get(active)
  const before=series?.points.filter(p=>p.period<active).at(-1)
  const change=current&&before?success(current)-success(before):null

  return <div className="performance-timeline">
    <form className="toolbar" onSubmit={e=>{e.preventDefault();setRequest({interval,count,end})}}>
      <label>Agrupar por<select value={interval} onChange={e=>setInterval(e.target.value as Interval)}>
        {Object.entries(intervals).map(([value,name])=><option key={value} value={value}>{name}</option>)}
      </select></label>
      <label>Quantidade de períodos<select value={count} onChange={e=>setCount(+e.target.value)}>
        {[6,12,24].map(n=><option key={n} value={n}>{n}</option>)}
      </select></label>
      <label>Até<input type="date" value={end} onChange={e=>setEnd(e.target.value)}/></label>
      <button className="primary-action" type="submit">Gerar gráfico</button>
      <label>Tema do gráfico<select value={themeValue} disabled={!data||!options.size} onChange={e=>{setTheme(e.target.value);setSelectedPeriod('')}}>
        {!themeValue&&<option value="">Sem temas observados</option>}
        {!!themeValue&&!options.has(themeValue)&&<option value={themeValue}>{describe(JSON.parse(themeValue))}</option>}
        {[...options.keys()].sort((a,b)=>describe(JSON.parse(a)).localeCompare(describe(JSON.parse(b)),'pt-BR')).map(key=>
          <option key={key} value={key}>{describe(JSON.parse(key))}</option>)}
      </select></label>
    </form>
    {error?<p role="alert">{error}</p>:!request?null:!data?<p role="status">Calculando evolução…</p>:!series?<p>Sem observações para este tema e perspectiva nos períodos selecionados.</p>:<>
      <div className="toolbar" role="group" aria-label="Visualização do desempenho">
        <button aria-pressed={display==='rate'} onClick={()=>setDisplay('rate')}>Taxa de acertos</button>
        <button aria-pressed={display==='count'} onClick={()=>setDisplay('count')}>Contagem de acertos e falhas</button>
      </div>
      {display==='count'&&<p className="performance-legend"><span className="performance-correct">● Acertos</span> <span className="performance-incorrect">■ Falhas</span></p>}
      <PeriodChart periods={chartPeriods} points={points} interval={request.interval} mode={display} active={active}/>
      {chartPeriods.at(-1)?.partial&&<small>* Último período parcial, até {formatDate(chartPeriods.at(-1)!.end,{dateStyle:'short'})}.</small>}
      <div className="toolbar performance-period-detail">
        <label>Período em destaque<select value={chartPeriods[active].start} onChange={e=>setSelectedPeriod(e.target.value)}>
          {chartPeriods.map(p=><option key={p.start} value={p.start}>{periodName(p,request.interval)}</option>)}
        </select></label>
        {current?<ResultsBar correct={current.correct} incorrect={current.incorrect}/>:<p>Sem observações no período.</p>}
        {change!==null&&before&&<p>Variação de {deltaFormat.format(100*change)} p.p. em relação a {periodName(chartPeriods[before.period],request.interval)}.</p>}
      </div>
      <details className="table-scroll"><summary>Ver valores por período</summary>
        <table><thead><tr><th>Período</th><th>Acertos de oportunidades</th></tr></thead>
          <tbody>{chartPeriods.map((p,i)=>{const point=points.get(i);return <tr key={p.start}>
            <th scope="row">{periodName(p,request.interval)}{p.partial?' (parcial)':''}</th>
            <td>{point?<ResultsBar correct={point.correct} incorrect={point.incorrect}/>: 'Sem observações'}</td>
          </tr>})}</tbody>
        </table>
      </details>
    </>}
  </div>
}

export default function PerformanceTimeline(props:Parameters<typeof TimelineContent>[0]){
  const [requested,setRequested]=useState(false)
  return <details className="panel performance-evolution" onToggle={e=>{if(e.currentTarget.open)setRequested(true)}}>
    <summary>Evolução por período</summary>
    {requested&&<TimelineContent {...props}/>}
  </details>
}
