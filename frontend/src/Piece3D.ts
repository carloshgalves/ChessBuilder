type Vertex = [number, number, number]
type Face = Vertex[]
type Profile = [number, number][]

const pedestal: Profile = [[0,0],[.45,0],[.48,.05],[.48,.10],[.41,.13],[.40,.20],[.33,.22]]
const profiles: Record<string, Profile> = {
 p:[[.28,.26],[.17,.52],[.25,.55],[.25,.61],[.14,.64],[.21,.70],[.23,.79],[.18,.87],[.09,.93],[0,.94]],
 b:[[.28,.28],[.16,.74],[.23,.76],[.23,.82],[.15,.84],[.21,.89],[.20,1.01],[.10,1.15],[.07,1.21],[0,1.24]],
 n:[[.30,.29],[.26,.42],[.22,.50],[0,.50]],
 r:[[.32,.29],[.24,.71],[.31,.76],[.34,.86],[.32,.93],[.25,.93],[.24,.83],[0,.83]],
 q:[[.29,.28],[.17,.76],[.22,.84],[.28,.92],[.31,1.11],[.23,1.14],[.14,1.02],[0,1.02]],
 k:[[.30,.28],[.18,.76],[.23,.85],[.29,.92],[.27,1.04],[.18,1.12],[.08,1.12],[0,1.12]],
}
const cache = new Map<string,string>()

export function renderedPiece(style:string, symbol:string):string {
 const key=style+symbol
 const cached=cache.get(key)
 if(cached)return cached
 const kind=symbol.toLowerCase()
 const canvas=document.createElement('canvas'); canvas.width=canvas.height=160
 const ctx=canvas.getContext('2d')
 if(!ctx)return ''
 const faces:Face[]=[]
 const radial=[...pedestal,...profiles[kind]]
 const segments=48
 const point=(i:number, r:number, z:number):Vertex=>[Math.cos(i/segments*2*Math.PI)*r,Math.sin(i/segments*2*Math.PI)*r,z]
 for(let j=1;j<radial.length;j++){
  const [a,z]=radial[j-1], [b,w]=radial[j]
  for(let i=0;i<segments;i++)faces.push([point(i,a,z),point(i+1,a,z),point(i+1,b,w),point(i,b,w)])
 }
 function extrusion(outline:[number,number][], thickness:number){
  const front=outline.map(([x,z]):Vertex=>[x,-thickness,z])
  const back=outline.map(([x,z]):Vertex=>[x,thickness,z])
  faces.push(front,[...back].reverse())
  front.forEach((v,i)=>{const j=(i+1)%front.length;faces.push([v,back[i],back[j],front[j]])})
 }
 if(kind==='n')extrusion([[-.27,.34],[.25,.34],[.27,.70],[.14,.94],[.02,1.02],[.03,1.15],[-.12,1.08],[-.21,1.01],[-.40,.77],[-.35,.65],[-.20,.62],[-.05,.71],[-.20,.49]],.13)
 if(kind==='k')extrusion([[-.06,1.09],[.06,1.09],[.06,1.21],[.17,1.21],[.17,1.31],[.06,1.31],[.06,1.41],[-.06,1.41],[-.06,1.31],[-.17,1.31],[-.17,1.21],[-.06,1.21]],.045)
 if(kind==='r'||kind==='q'){
  const top=kind==='r'?.93:1.11
  for(let i=0;i<segments;i+=8){
   const a=point(i,.28,top), b=point(i+4,.28,top), c=point(i+4,.23,top), d=point(i,.23,top)
   const up=(v:Vertex):Vertex=>[v[0],v[1],top+(kind==='r'?.13:.11)]
   const lower=[a,b,c,d]
   faces.push(lower.map(up))
   lower.forEach((v,j)=>{const next=lower[(j+1)%4];faces.push([v,next,up(next),up(v)])})
  }
 }
 const side=symbol===symbol.toUpperCase()
 const base=style==='ceramic-3d'?(side?[239,238,216]:[62,86,122]):(side?[218,174,111]:[112,64,39])
 const angle=.33
 const rotate=([x,y,z]:Vertex):Vertex=>[x*Math.cos(angle)-y*Math.sin(angle),x*Math.sin(angle)+y*Math.cos(angle),z]
 const depth=([,y,z]:Vertex)=>-y*.92+z*.39
 const project=([x,y,z]:Vertex)=>[80+x*92,133-y*34-z*77]
 ctx.fillStyle='#0006'
 ctx.beginPath();ctx.ellipse(83,133,47,15,0,0,Math.PI*2);ctx.fill()
 const rotated=faces.map(face=>face.map(rotate))
 const average=(face:Face)=>face.reduce((total,v)=>total+depth(v),0)/face.length
 rotated.sort((a,b)=>average(a)-average(b))
 for(const face of rotated){
  const [a,b,c]=face
  const u=b.map((v,i)=>v-a[i]),v=c.map((v,i)=>v-a[i])
  const normal=[u[1]*v[2]-u[2]*v[1],u[2]*v[0]-u[0]*v[2],u[0]*v[1]-u[1]*v[0]]
  const length=Math.hypot(...normal)||1
  const lighting=.62+.38*Math.max(0,(-.48*normal[0]-.64*normal[1]+.60*normal[2])/length)
  ctx.fillStyle='rgb('+base.map(n=>Math.round(n*lighting)).join(',')+')'
  ctx.strokeStyle=ctx.fillStyle;ctx.lineWidth=.7
  ctx.beginPath()
  face.forEach((vertex,i)=>{const [x,y]=project(vertex);if(i)ctx.lineTo(x,y);else ctx.moveTo(x,y)})
  ctx.closePath();ctx.fill();ctx.stroke()
 }
 const url=canvas.toDataURL()
 cache.set(key,url)
 return url
}
