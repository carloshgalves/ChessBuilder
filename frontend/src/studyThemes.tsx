import {useEffect,useState} from 'react'
import {api} from './api'

export type ThemeGroups=Record<string,Record<string,string>>
export type ThemeCatalog={groups:ThemeGroups,all_groups?:ThemeGroups,tactical_groups:string[],engine_only:string[],openings:{key:string,name:string}[]}

const groupLabels:Record<string,string>={recommended:'Recomendado',strategy:'Estratégia',material:'Material de finais',
  tactics:'Motivos táticos',advanced:'Motivos avançados',mate:'Xeque-mates',mate_patterns:'Temas de mate',
  special:'Movimentos especiais',objective:'Objetivos',distance:'Distância',opening:'Aberturas',endgame_technique:'Técnicas de finais'}

export const phaseLabel=(value:string)=>({opening:'Abertura',middlegame:'Meio-jogo',endgame:'Final'}[value] ?? value)
export const speedLabel=(value:string)=>({bullet:'Bullet',blitz:'Blitz',rapid:'Rápido',classical:'Clássico',unknown:'Ritmo não registrado'}[value] ?? value)
export const sourceLabel=(value:string)=>({personal:'Exercícios das minhas partidas',historical:'Grandes mestres',historical_study:'Estudo histórico',
  lichess:'Lichess',book:'Livros',opening:'Aberturas',endgame:'Finais',endgame_recognition:'Reconhecimento de finais'}[value] ?? value)

let catalogCache:ThemeCatalog|undefined
export function useThemeCatalog(enabled=true){
  const [catalog,setCatalog]=useState(catalogCache),[catalogError,setCatalogError]=useState('')
  useEffect(()=>{
    if(!enabled||catalogCache)return
    const controller=new AbortController()
    void api<ThemeCatalog>('/explorer/themes',{signal:controller.signal}).then(data=>{
      if(!controller.signal.aborted){catalogCache=data;setCatalog(data)}
    }).catch(e=>{if(!controller.signal.aborted)setCatalogError(String(e))})
    return ()=>controller.abort()
  },[enabled])
  return {catalog:catalog??catalogCache,catalogError}
}

export function themeLabels(catalog:ThemeCatalog|undefined){
  return Object.assign({},...Object.values(catalog?.all_groups??catalog?.groups??{})) as Record<string,string>
}

export function ThemeOptions({groups}: {groups:ThemeGroups|undefined}){
  return <>{Object.entries(groups??{}).map(([group,themes])=><optgroup key={group} label={groupLabels[group]??group}>
    {Object.entries(themes).map(([key,label])=><option key={key} value={key}>{label}</option>)}
  </optgroup>)}</>
}
