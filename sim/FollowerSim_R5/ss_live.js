const fresh=['C','O','G'],arms=['B','S',...fresh],scenes=['cross','twin','tree']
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
 else document.getElementById('app').textContent='FollowerSim · S Ablation · '+S.done+'/100 · '+(S.condition?'#'+S.condition.round+' · '+(S.index/20).toFixed(1)+' s':'ครบ 100 รอบ')
}
async function prep(){
 if(!S.condition)return
 const i=S.condition.round
 if(i!==liveSeed){series=await api('base/'+i);liveSeed=i}
 for(const a of fresh)series[a]={series:Object.fromEntries(scenes.map(s=>[s,S.series?.[a+s]||[]]))}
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
   // One exposure per distinct camera pose and world state at this instant.
   // Re-rendering an identical view can change mixer and shadow state.
   const treeImages=new Map()
   function renderTree(a){
    const shot=S.live[a+'tree']
    const key=JSON.stringify([shot.pose,shot.travel,shot.tree,shot.guest])
    if(!treeImages.has(key))treeImages.set(key,camera.snap('tree',shot))
    return treeImages.get(key)
   }
   const pics=await Promise.all([camera.snap('cross',S.live.Ccross),camera.snap('twin',S.live.Ctwin),...fresh.map(renderTree)])
   const z=await api('step',new Blob([new Uint32Array([last,S.index,...pics.map(p=>p.size)]),...pics]))
   if(z.resync){await sync();continue}
   const data=z.tail||z.live
   for(const a of fresh)for(const s of scenes)series[a].series[s].push(...data[a+s].rows)
   S=z
   if(z.last){historyRows.push(z.last);await prep()}
   paint()
  }
 }finally{document.removeEventListener('visibilitychange',wake);if(lock&&!lock.released)await lock.release()}
}
function fail(e){
 if(!location.hash&&/Camera mismatch/.test(e.message)&&S?.condition){
  const key='ss-reload-'+S.condition.seed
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
  t.src='ss_view.js'
  t.onload=()=>{loading=false;if(window.paintR)paint()}
  t.onerror=()=>{loading=false}
  document.head.append(t)
 },7000)
}
run().catch(fail)
