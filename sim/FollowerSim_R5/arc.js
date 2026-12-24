const arms=['P','N','O']
let S,historyRows=[],series,view
async function api(url,body){
 const z=await (await fetch(url,body?{method:'POST',headers:{'Content-Type':'application/octet-stream'},body}:{})).json()
 if(z.error)throw Error(z.error)
 return z
}
function paint(){
 if(window.paintArcs)window.paintArcs()
 else document.getElementById('msg').textContent='ตรวจแล้ว '+S.done+'/100 · '+(S.condition?'#'+S.condition.round+' · '+(S.index/20).toFixed(1)+' s':'ครบทุกชุด')
}
const supplement=new Map()
async function complete(){
 if(!S.condition&&historyRows.length<100){
  const missing=Array.from({length:100},(_,i)=>i+1).filter(n=>!historyRows.some(z=>z.num===n))
  for(const n of missing)try{
   if(!supplement.has(n))supplement.set(n,(await api('review/'+n)).summary)
   historyRows.push(supplement.get(n))
  }catch{console.warn('Unavailable',n)}
  S.done=historyRows.length
 }
}
async function sync(){
 S=await api('state');historyRows=S.history;series=S.series;await complete();paint()
}
async function run(){
 await sync()
 if(!S.condition)return
 view=await import('./camera.js');await view.setup()
 let last=0,lock
 async function wake(){if(!document.hidden&&navigator.wakeLock&&(!lock||lock.released))try{lock=await navigator.wakeLock.request('screen')}catch{}}
 document.addEventListener('visibilitychange',wake)
 try{
 while(S.condition){
  const c=S.condition
  if(c.round!==last){await wake();view.terrain(c.rough);view.light(c.light);last=c.round}
  const pics=await Promise.all(arms.map(a=>view.snap('tree',S.live[a])))
  const head=new Uint32Array([c.round,S.index,...pics.map(p=>p.size)])
  const z=await api('step',new Blob([head,...pics]))
  if(z.resync){await sync();continue}
  for(const a of arms)series[a].push(...(z.tail||z.live)[a].rows)
  S=z
  if(z.last){
   historyRows.push(z.last)
   await complete()
   if(S.condition)series={P:[],N:[],O:[]}
  }
  paint()
 }
 }finally{document.removeEventListener('visibilitychange',wake);if(lock&&!lock.released)await lock.release()}
}
function fail(e){console.error(e);const p=document.createElement('p');p.textContent='หยุด · '+e.message;document.body.prepend(p)}
async function watch(){
 if(window.PACK){historyRows=PACK.list;S={done:historyRows.length};paint();return}
 do{
  await sync()
  if(!S.condition)break
  await new Promise(res=>setTimeout(res,window.reviewing?5200:350))
 }while(true)
}
;(location.hash||window.PACK?watch():run()).catch(fail)
