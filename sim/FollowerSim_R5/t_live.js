const arms=['I','C','T'],scenes=['cross','twin','tree']
let historyRows=[],series={},S,liveSeed=0
async function api(url,body){
 const result=await fetch(url,body?{method:'POST',headers:{'Content-Type':'application/octet-stream'},body}:{})
 if(!result.ok)throw Error((await result.text()).slice(0,240))
 const z=await result.json()
 if(z.error)throw Error(z.error)
 return z
}
function paint(){
 if(window.paintR)window.paintR()
 else document.getElementById('app').textContent='FollowerSim · R−I / S−C / T · '+S.done+'/100 · '+(S.condition?'#'+S.condition.round+' · '+(S.index/20).toFixed(1)+' s':'ครบ 100 รอบ')
}
async function prep(){
 if(!S.condition)return
 const i=S.condition.round
 if(i!==liveSeed){series=await api('base/'+i);liveSeed=i}
 series.T={series:S.series||Object.fromEntries(scenes.map(s=>[s,[]]))}
}
async function sync(){
 S=await api('state');historyRows=S.history
 await prep();paint()
}
async function run(){
 if(window.PACK){historyRows=PACK.list;S={done:historyRows.length};paint();return}
 await sync()
 if(!S.condition)return
 if(location.hash){
  while(S.condition){await new Promise(res=>setTimeout(res,window.reviewing?3500:650));await sync()}
  return
 }
 const camera=await import('./camera.js');await camera.setup()
 let lock,last=0
 async function wake(){if(!document.hidden&&navigator.wakeLock&&(!lock||lock.released))try{lock=await navigator.wakeLock.request('screen')}catch{}}
 document.addEventListener('visibilitychange',wake)
 try{
  while(S.condition){
   const c=S.condition
   if(last!==c.round){last=c.round;await wake();camera.terrain(c.rough);camera.light(c.light)}
   const pics=await Promise.all(scenes.map(s=>camera.snap(s,S.live[s])))
   const z=await api('step',new Blob([new Uint32Array([last,S.index,...pics.map(p=>p.size)]),...pics]))
   if(z.resync){await sync();continue}
   const data=z.tail||z.live
   for(const s of scenes)series.T.series[s].push(...data[s].rows)
   S=z
   if(z.last){historyRows.push(z.last);await prep()}
   paint()
  }
 }finally{document.removeEventListener('visibilitychange',wake);if(lock&&!lock.released)await lock.release()}
}
function fail(e){
 if(!location.hash&&/Camera mismatch/.test(e.message)&&S?.condition){
  const key='t-reload-'+S.condition.seed
  if(!sessionStorage.getItem(key)){sessionStorage.setItem(key,'1');setTimeout(()=>location.reload(),1200)}
 }
console.error(e);let x=document.createElement('p');x.style.color='#ff9089';x.textContent='หยุด · '+e.message;document.body.prepend(x)}
if(!window.paintR){
 let loading=false
 const reload=setInterval(async()=>{
  if(loading)return
  if(window.paintR){clearInterval(reload);return}
  if(!S)return
  loading=true
  const t=document.createElement('script')
  t.src='t_view.js'
  t.onload=()=>{loading=false;if(window.paintR)paint()}
  t.onerror=()=>{loading=false}
  document.head.append(t)
 },7000)
}
run().catch(fail)
