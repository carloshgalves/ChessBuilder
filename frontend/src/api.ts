function httpErrorMessage(body:string):string{
 try{
  const detail=JSON.parse(body)?.detail
  return typeof detail==='string'?detail:body
 }catch{
  return body
 }
}

export async function api<T>(path:string, init?:RequestInit):Promise<T>{
 const res=await fetch('/api'+path,{...init,headers:{'Content-Type':'application/json',...init?.headers}});
 if(!res.ok) throw new Error(httpErrorMessage(await res.text()));
 return res.json() as Promise<T>;
}
