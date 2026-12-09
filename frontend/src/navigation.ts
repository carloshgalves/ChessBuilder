export const pageLabels={
 dashboard:'Visão geral',profile:'Meu perfil',library:'Partidas',import:'Importar',analysis:'Análise',
 training:'Táticas',repertoire:'Aberturas',endgames:'Finais',woodpecker:'Repetição',coach:'Treinador',
 goals:'Objetivos',models:'Partidas modelo',historical:'História',books:'Livros',
 bots:'Adversários',tournaments:'Torneios',
}

export function canonicalSearch(search:string){
 const params=new URLSearchParams(search)
 if(params.has('game')||params.has('exercise')||params.has('coach')||params.has('cycle')||params.has('bot'))return search
 const view=params.get('view')
 if(params.get('page')==='events'){
  params.set('page','historical')
 }else if(params.get('page')==='repertoire'&&view==='lines'){
  params.delete('view')
 }else if(params.get('page')==='training'){
  if(view==='stats'){
   params.set('page','dashboard')
   params.set('view','training')
  }else if(view==='middlegame'){
   params.delete('view')
   params.set('phase','middlegame')
  }else if(view==='models'||view==='themes'){
   params.set('page','models')
   params.delete('view')
   if(view==='models'){
    params.set('phase','middlegame')
    if(!params.has('topic'))params.set('topic','hanging_pawns')
   }
  }else return search
 }else return search
 return '?'+params
}

/** Returns only an in-app query; a game cannot be its own return destination. */
export function reviewReturn(search:string){
 const value=new URLSearchParams(search).get('return_to')
 if(!value?.startsWith('?'))return null
 const params=new URLSearchParams(value)
 if(params.has('game'))return null
 const destination=canonicalSearch(value)
 const searchParams=new URLSearchParams(destination)
 const page=searchParams.has('exercise')?'training':searchParams.has('coach')?'coach':searchParams.has('cycle')?'woodpecker':searchParams.get('page')
 const label=page&&Object.hasOwn(pageLabels,page)?pageLabels[page as keyof typeof pageLabels]:'Voltar'
 return {search:destination,label}
}

export function gameLinkWithOrigin(href:string,current:string,page:string,base:string){
 const dest=new URL(href,base),source=new URL(base)
 if(dest.origin!==source.origin||dest.pathname!==source.pathname||!dest.searchParams.has('game')||dest.searchParams.has('from')||dest.searchParams.has('return_to')||page==='library')return null
 dest.searchParams.set('return_to',current||'?page='+page)
 return dest.pathname+dest.search+dest.hash
}
