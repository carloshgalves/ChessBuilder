const labels:Record<string,string>={endgames:'Finais',training:'Treino',woodpecker:'Woodpecker',coach:'Treinador',repertoire:'Aberturas',historical:'História',tournaments:'Torneios',dashboard:'Visão geral'}

export function canonicalSearch(search:string){
 const params=new URLSearchParams(search)
 if(params.get('page')!=='events'||params.has('game'))return search
 params.set('page','historical')
 return '?'+params
}

/** Returns only an in-app query; a game cannot be its own return destination. */
export function reviewReturn(search:string){
 const value=new URLSearchParams(search).get('return_to')
 if(!value?.startsWith('?'))return null
 const params=new URLSearchParams(canonicalSearch(value))
 if(params.has('game'))return null
 const page=params.get('page')||(params.has('coach')?'coach':params.has('cycle')?'woodpecker':params.has('exercise')?'training':'')
 return {search:canonicalSearch(value),label:labels[page]||'Voltar'}
}

export function gameLinkWithOrigin(href:string,current:string,page:string,base:string){
 const dest=new URL(href,base),source=new URL(base)
 if(dest.origin!==source.origin||dest.pathname!==source.pathname||!dest.searchParams.has('game')||dest.searchParams.has('from')||dest.searchParams.has('return_to')||page==='library')return null
 dest.searchParams.set('return_to',current||'?page='+page)
 return dest.pathname+dest.search+dest.hash
}
