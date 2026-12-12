// Views render String(error). Keep response bodies and native browser messages private.
class RequestError extends Error {
  override toString(){return this.message}
}

function message(status:number,code?:unknown){
  switch(status){
    case 400:
    case 422:
      if(code==='no_personal_games')return 'Nenhuma partida pessoal encontrada. Escolha outro ritmo ou importe partidas.'
      if(code==='no_eligible_positions')return 'Nenhuma posição disponível. Analise suas partidas recentes antes de gerar exercícios.'
      return 'Confira os dados informados e tente novamente.'
    case 404: return 'Este item não está disponível. Atualize a página e tente novamente.'
    case 409: return 'Os dados mudaram. Atualize a página e tente novamente.'
    case 429: return 'Aguarde um momento e tente novamente.'
    default: return 'Não foi possível concluir a ação. Tente novamente em instantes.'
  }
}

export async function api<T>(path:string, init?:RequestInit):Promise<T>{
  try{
    const res=await fetch('/api'+path,{...init,headers:{'Content-Type':'application/json',...init?.headers}})
    if(!res.ok){
      const code=res.status===422?(await res.json().catch(()=>null))?.code:undefined
      throw new RequestError(message(res.status,code))
    }
    return await res.json() as T
  }catch(error){
    if(error instanceof RequestError||init?.signal?.aborted)throw error
    throw new RequestError(message(0))
  }
}
