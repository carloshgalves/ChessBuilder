export const gameZone=()=>Intl.DateTimeFormat().resolvedOptions().timeZone||'UTC'

export function gameDate(game:{played_at:string|null,date_uncertain?:number}){
 const value=game.played_at
 if(!value)return 'Data não registrada · precisão insuficiente'
 if(game.date_uncertain)return value+' · precisão incerta'
 if(/^\d{4}-\d{2}-\d{2}$/.test(value))return value.split('-').reverse().join('/')
 return new Date(value).toLocaleString('pt-BR',{timeZone:gameZone()})
}
