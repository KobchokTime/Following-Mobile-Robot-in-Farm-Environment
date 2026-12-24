const $=k=>document.getElementById(k),off=window.RECORD
const arms=['P','AG','AC','GC','A','G','C','N'],labels=['H+P','A+G','A+C','G+C','+ A','+ G','+ C','N'],fresh=arms.slice(1,4)
const mint='#60e6c1',amber='#ffbf71',red='#ff778c'
const colors=[amber,'#9fc4ff','#b69dff','#fb9dbe','#91dccb','#d9cf83','#b9cbfc',mint],sc=['cross','twin','tree'],names=['เดินตัดหน้า','เสื้อเหมือนกัน','ผ่านหลังต้นไม้']
let S,H,plan,view,live,archive,rev=0,at=0,token=0,playing=false
const sum=(a,fn)=>a.reduce((n,x)=>n+Number(fn(x)),0),med=(a,k)=>{const x=a.map(r=>r[k]).sort((a,b)=>a-b);return x.length?(x[x.length>>1]+x[(x.length-1)>>1])/2:NaN}
const fmt=(x,n=2)=>Number.isFinite(x)?x.toFixed(n):'—'
const row=(i,values)=>'<tr><td style="color:'+colors[i]+'">● '+labels[i]+'</td>'+values.map(v=>'<td>'+v+'</td>').join('')+'</tr>'
async function api(path,body){
 const r=await fetch('/'+path,body===undefined?{}:{method:'POST',headers:{'Content-Type':'application/octet-stream'},body})
 if(!r.ok)throw Error((await r.text()).slice(0,180))
 const z=await r.json();if(z.error)throw Error(z.error);return z
}
$('cards').innerHTML=sc.map((s,i)=>'<article><div class="row"><h2>'+names[i]+'</h2><span class="num" id="time'+s+'"></span></div><canvas width="640" height="400" id="pic'+s+'"></canvas><canvas class="radar" width="640" height="214" id="rad'+s+'"></canvas><div class="over"><table><thead><tr><th>รุ่น</th><th>ระยะ m</th><th>ในช่วง %</th><th>LOST s</th><th>'+(i===2?'HOLD ไกล s</th><th>ขอบ cm':'ถูกคน %')+'</th></tr></thead><tbody id="v'+s+'"></tbody></table></div><small id="state'+s+'"></small></article>').join('')
// Local 10 cm grid and planner telemetry, sampled at the camera stamp.
// The map is a measured scene. Only the short white arc is a command preview.
const lime='#51f5aa',cyan='#57baff',violet='#df9bff'
function stroke(g,list,col,width,dash=[]){
 g.strokeStyle=col;g.lineWidth=width;g.setLineDash(dash);g.beginPath()
 let pen=false
 for(const point of list){
  if(!point){pen=false;continue}
  if(pen)g.lineTo(...point);else g.moveTo(...point)
  pen=true
 }
 g.stroke();g.setLineDash([])
}
function mark(g,pos,c,r,hollow=false){
 if(!pos)return
 g.beginPath();g.arc(...pos,r,0,Math.PI*2)
 if(hollow){g.lineWidth=3;g.strokeStyle=c;g.stroke()}else{g.fillStyle=c;g.fill()}
}
function drawPlan(g,h,project,scale){
 if(!h)return
 const shape=(route,col,dash)=>{
  if(!route)return
  const path=[[0,0],...route],points=[]
  for(let i=1;i<path.length;i++)for(let j=0;j<=20;j++){
   let u=j/20
   points.push(project(path[i][0]*u+path[i-1][0]*(1-u),path[i][1]*u+path[i-1][1]*(1-u)))
  }
  stroke(g,points,col,4,dash)
 }
 if(h.trail)for(const p of h.trail)mark(g,project(...p),'#ffad62',4)
 if(h.obstacle){
  const [x,y]=h.obstacle
  for(const r of [.21,h.radius??.60]){
   const circle=Array.from({length:65},(_,i)=>project(x+r*Math.cos(i*Math.PI/32),y+r*Math.sin(i*Math.PI/32)))
   stroke(g,circle,r>.3?'#ffc64d':'#ff6774',3,r>.3?[7,5]:[])
  }
 }
 shape(h.curve,'#ffbf71',[6,4]);shape(h.alt,cyan,[7,5]);shape(h.path,lime,[])
 if(h.path)mark(g,project(...h.path[0]),lime,8,true)
 if(h.goal)mark(g,project(...h.goal),violet,9,true)
 if(h.cmd){
  const [v,w]=h.cmd
  const arc=Array.from({length:25},(_,j)=>{let t=j/20;return Math.abs(w)<1e-4?project(v*t,0):project(v*Math.sin(w*t)/w,v*(1-Math.cos(w*t))/w)})
  stroke(g,arc,'white',3,[4,4])
 }
}
function gridCells(h,plot){
 const bytes=atob(h.cells)
 for(let i=0;i<bytes.length;i++){
  let z=bytes.charCodeAt(i)
  if(z)for(let k=0;k<4;k++){
   const n=4*i+k,v=(z>>(2*k))&3
   if(v)plot((Math.floor(n/40)-5.5)*.1,(n%40-19.5)*.1,v)
  }
 }
}
function radar(s,h){
 const g=$('rad'+s).getContext('2d')
 g.fillStyle='#07131c';g.fillRect(0,0,640,214)
 if(!h)return
 const P=(x,y)=>[60+x*84,107-y*84]
 g.save();g.beginPath();g.rect(0,0,345,214);g.clip()
 gridCells(h,(x,y,v)=>{const [a,b]=P(x,y);g.fillStyle=v===2?'#ff6774':'#193e47';g.fillRect(a-4,b-4,8,8)})
 for(let x=0;x<=3;x++)stroke(g,[P(x,-2),P(x,2)],'#37505c',1,[3,5])
 stroke(g,[P(-.6,0),P(3.4,0)],'#49616c',1)
 g.fillStyle='#4b8dad';g.fillRect(39,87,42,40)
 drawPlan(g,h,P,84)
 g.restore()
 g.font='bold 23px Consolas';g.fillStyle=h.mode==='REPLAN'?amber:mint;g.fillText(labels[+$('layer').value]+' / '+h.mode,360,38)
 g.fillStyle=['blocked','confirm'].includes(h.gate)?red:'#b2cadb';g.fillText(({blocked:'NO VALID ARC',confirm:'BRAKE CHECK',go:'ARC OK',release:'RELEASE'})[h.gate]||(!h.cmd?'NO NEW CMD':'DIRECT'),360,76)
 g.font='21px Consolas';g.fillStyle='white';g.fillText('v   '+(h.cmd?fmt(h.cmd[0])+' m/s':'—'),360,116)
 g.fillText('ω   '+(h.cmd?fmt(h.cmd[1])+' rad/s':'—'),360,151)
 g.font='18px Consolas';g.fillStyle='#9ab5c4';g.fillText(h.gap_set?'PRE-GAP  '+fmt(h.gap_set)+' m':h.kappa!=null?'κ  '+fmt(h.kappa)+' rad/m':'GRID  0.10 m  /  5 Hz',360,192)
}
function cameraPlan(g,h){
 if(!h)return
 // Pinhole projection in the body frame on locally level ground.
 const P=(x,y,z=0)=>x>.32?[320-457*y/(x-.204),240+457*(.855-z)/(x-.204)]:null
 drawPlan(g,h,P,1)
 gridCells(h,(x,y,v)=>{if(v==2)mark(g,P(x,y,.715),'#ff5268',4)})
 if(h.goal)mark(g,P(...h.goal,.90),violet,13,true)
 if(h.obstacle)mark(g,P(...h.obstacle,.715),amber,22,true)
}

function totals(){
 const n=H.length
 $('n').textContent=n+' / 100'
 let ref=0,main='',tree=''
 arms.forEach((k,i)=>{
  const a=H.map(r=>r[k]),b=a.flatMap(z=>sc.map(s=>z[s])),t=a.map(z=>z.tree)
  const count=(list,x)=>sum(list,z=>z[x]),far=count(t,'far_hold_s')
  if(!i)ref=far
  main+=row(i,[...sc.map(s=>sum(a,z=>z[s].passed)+'/'+n),count(b,'passed')+'/'+b.length,count(b,'switches'),fmt(count(b,'lost_s')),fmt(count(b,'far_hold_s')),count(b,'overlap')])
  tree+=row(i,[fmt(far),i?(far>ref?'+':'')+fmt(far-ref):'—',fmt(count(t,'lost_s')),fmt(med(t,'coverage')),fmt(med(t,'rmse'),3),count(t,'past'),count(t,'stalled'),sum(t,z=>z.final==='T')+'/'+n,count(t,'overlap')])
 })
 $('focus').innerHTML=[55,56,57,74,80].filter(i=>i<=n).map(i=>'<tr><td><button data-j="'+i+'">#'+i+'</button></td>'+arms.map(a=>{const f=H[i-1][a].tree;return '<td style="color:'+(f.overlap?red:f.stalled?amber:f.past?mint:'#9aafc2')+'">'+(f.overlap?'ซ้อน':f.stalled?'ค้าง '+fmt(f.peak_s,1)+' s':f.past?'พ้น':'ไม่พ้น')+'</td>'}).join('')+'</tr>').join('')||'<tr><td colspan="9">รอรอบ 55, 56, 57, 74 และ 80</td></tr>'
 $('totals').innerHTML=main;$('trees').innerHTML=tree
 $('grid').innerHTML=plan.map((c,i)=>{
  if(i>=n)return '<button disabled></button>'
  const pass=arms.map(a=>sum(sc,s=>H[i][a][s].passed)),bg=pass.map((p,j)=>(p===3?mint:p===0?'#fc7c89':'#cc914b')+' '+j*12.5+'% '+(j+1)*12.5+'%').join(',')
  return '<button data-j="'+(i+1)+'" class="'+(i+1===rev?'active':'')+'" title="#'+(i+1)+' · '+pass.join(' / ')+'" style="background:linear-gradient('+bg+')"></button>'
 }).join('')
 $('shortcuts').innerHTML=[[55,'N ค้าง'],[56,'N ค้าง'],[74,'N ค้าง'],[80,'N ค้าง'],[20,'G ซ้อนต้นไม้'],[34,'ถูกบัง'],[52,'หยุดรอ'],[57,'H+P ผ่าน'],[67,'N พ้นต้นไม้'],[82,'G+C สลับคน'],[84,'C ซ้อนต้นไม้']].filter(([i])=>i<=n).map(([i,t])=>'<button data-j="'+i+'">#'+i+' · '+t+'</button>').join('')
}
function gap(f){
 const [x,y,r]=f[12],u=x-f[5],v=y-f[6],ca=Math.cos(f[7]),sa=Math.sin(f[7])
 return Math.hypot(Math.max(0,Math.abs(u*ca+v*sa)-.25),Math.max(0,Math.abs(v*ca-u*sa)-.24))-r
}
function map(g,tracks,j){
 const now=tracks.map(x=>x[j]),f=now[0],xs=[...now.map(p=>p[5]),f[8],f[10]],left=Math.min(...xs)
 const scale=Math.min(90,490/Math.max(5,Math.max(...xs)-left),146/Math.max(1.4,Math.abs(f[9]),Math.abs(f[11]),...now.map(p=>Math.abs(p[6]))))
 const X=x=>87+scale*(x-left),Y=y=>200-scale*y
 g.fillStyle='#08121b';g.fillRect(0,0,640,400);g.fillStyle='#142838'
 for(let i=-9;i<30;i++){g.fillRect(X(i),0,1,400);g.fillRect(0,Y(i),640,1)}
 function dot(x,y,r,c,t){g.fillStyle=c;g.beginPath();g.arc(X(x),Y(y),r*scale,0,7);g.fill();g.font='bold 15px Consolas';g.fillText(t,X(x)-18,Y(y)-r*scale-5)}
 if(f[12])dot(...f[12],'#e0ab59','TREE')
 dot(f[8],f[9],.2,'#79e5aa','TARGET');dot(f[10],f[11],.2,'#ff778c','OTHER')
 for(let i=0;i<arms.length;i++){
  const p=now[i];g.strokeStyle=colors[i];g.lineWidth=3;g.setLineDash([12-i,i%4*2]);g.beginPath()
  for(let h=0;h<=j;h++){let u=tracks[i][h];g.lineTo(X(u[5]),Y(u[6]))}
  g.stroke();g.setLineDash([]);g.save();g.translate(X(p[5]),Y(p[6]));g.rotate(-p[7])
  if(p[14])g.strokeStyle='#ff5060'
  const a=scale*.25,b=scale*.24
  g.strokeRect(-a,-b,2*a,2*b);g.beginPath();g.moveTo(0,0);g.lineTo(1.4*a,0);g.stroke();g.restore()
  g.fillStyle=colors[i];g.font='bold 18px Consolas';g.fillText(['P','AG','AC','GC','A','G','C','N'][i],X(p[5])-58+34*(i%4),Y(p[6])+b+22+18*Math.floor(i/4))
 }
}
function treeGap(lines){
 const g=$('gapChart').getContext('2d'),palette=colors
 const x=t=>54+36*t,top=Math.max(2,Math.ceil(Math.max(...lines.flat().map(p=>p[1]))*2)/2)
 const y=d=>162-d*148/top
 g.clearRect(0,0,1180,198)
 g.fillStyle='#16443f';g.fillRect(x(0),y(1.5),1080,y(.9)-y(1.5))
 g.font='14px Consolas';g.textAlign='right'
 for(const d of [0,.9,1.5,top]){
  g.fillStyle='#a4bbc9';g.fillText(d.toFixed(1),45,y(d)+5)
  g.fillStyle='#486074';g.fillRect(54,y(d),1080,1)
 }
 g.textAlign='center'
 for(let t=0;t<=30;t+=5){
  g.fillStyle='#a4bbc9';g.fillText(t+' s',x(t),184)
  g.fillStyle='#aac4da24';g.fillRect(x(t),14,1,148)
 }
 const budget=[]
 lines.forEach((frames,i)=>{
  g.beginPath();g.strokeStyle=palette[i];g.lineWidth=2.4
  frames.forEach(([t,d],j)=>j?g.lineTo(x(t),y(d)):g.moveTo(x(t),y(d)))
  g.stroke()
  const p=frames.at(-1)
  g.fillStyle=palette[i];g.beginPath();g.arc(x(p[0]),y(p[1]),4,0,Math.PI*2);g.fill()
  const outside=sum(frames,q=>q[1]<.899999999||q[1]>1.500000001)
  budget.push('<b style="color:'+palette[i]+'">'+labels[i]+'　'+outside+' / 90</b>'+(outside>90?' เกินเกณฑ์':''))
 })
 $('budget').innerHTML=budget.join('　　 ')
}
function render(){
 const c=rev?plan[rev-1]:S.condition;if(!c)return
 const source=rev?archive:live, j=rev?at:source[arms[1]].tree.length-1
 $('detail').textContent=(rev?'ย้อนหลัง':'กำลังรัน')+' #'+c.round+' · seed '+c.seed+' · '+c.pace+' m/s · พื้น '+c.rough+' mm · หน่วง '+Math.round(c.delay*1000)+' ms'
 if(j<0)return
 treeGap(arms.map(a=>source[a].tree.slice(0,j+1)))
 sc.forEach(s=>{
  const tracks=arms.map(a=>source[a][s])
  if(rev||!+$('view').value)map($('pic'+s).getContext('2d'),tracks,j)
  let k=+$('layer').value,h=tracks[k][j&~3][17]
  $('rad'+s).style.display=$('adas').checked?'block':'none'
  if($('adas').checked)radar(s,h)
  $('time'+s).textContent=fmt(j/20)+' / 30 s'
  $('v'+s).innerHTML=tracks.map((a,i)=>{
   let far=0,lost=0,band=0,ok=0;const p=a[j]
   for(let h=0;h<=j;h++){const x=a[h];band+=x[1]>=.899999999&&x[1]<=1.500000001;if(h<j){far+=x[2]==='HOLD'&&x[1]>1.500000001;lost+=x[2]==='LOST';ok+=x[3]==='T'}}
   return row(i,[fmt(p[1]),fmt(100*band/(j+1),1),fmt(lost/20),...(s==='tree'?[fmt(far/20)]:[]),s==='tree'?fmt(100*gap(p),1):fmt(100*ok/j,1)])
  }).join('')
  $('state'+s).innerHTML=tracks.map((a,i)=>{const p=a[j];return '<span style="color:'+(p[14]||p[3]==='D'?'#ff7685':colors[i])+'">'+labels[i]+' '+(p[14]?'OVERLAP':p[3]==='D'?'ตามผิดคน':p[16]?.toUpperCase()||p[2])+(rev?(H[rev-1][arms[i]][s].passed?' ✓':' ×'):'')+'</span>'}).join(' · ')
 })
}
function status(){
 $('bar').style.width=(H.length+(S.condition?S.index/601:0))+'%'
 $('status').textContent=!S.condition?'ครบ 100 รอบ · 2,400 ผล':S.paused?'พักแล้ว':'● LIVE　'+S.condition.round+' / 100'
 $('pause').disabled=!S.condition;$('pause').textContent=S.paused?'ต่อ':'พัก'
 $('view').disabled=!!rev||!S.condition
}
function stop(){playing=false;$('play').textContent='เล่น'}
async function unpack(b64){
 const bytes=Uint8Array.from(atob(b64),c=>c.charCodeAt(0))
 return new Response(new Blob([bytes]).stream().pipeThrough(new DecompressionStream('gzip'))).json()
}
async function review(i,second){
 const id=++token;stop()
 if(i===82)$('layer').value='3'
 const rr=off?await unpack(off.frames[i-1]):await api('review/'+i)
 if(id!==token)return
 archive=rr;rev=i;at=Math.round(20*(second??(plan[i-1].event+.25)))
 $('view').value='0';$('play').disabled=$('seek').disabled=false;$('seek').value=at;totals();render();status()
}
$('focus').onclick=$('grid').onclick=e=>{if(e.target.dataset.j)review(+e.target.dataset.j).catch(fail)}
$('shortcuts').onclick=e=>{let i=+e.target.dataset.j;if(i)review(i,({55:22,56:22,74:22,80:22,52:25,16:30,20:19.8,26:23.2,43:18.6,57:16,67:30,82:13.3,84:30})[i]).catch(fail)}
$('latest').onclick=()=>{if(!S.condition)return review(H.length).catch(fail);token++;rev=0;stop();$('play').disabled=$('seek').disabled=true;status();totals();render()}
$('play').onclick=()=>{if(playing)return stop();if(at>=600)at=0;playing=true;$('play').textContent='หยุด'}
$('seek').oninput=e=>{stop();at=+e.target.value;render()}
$('layer').onchange=$('adas').onchange=render
$('view').onchange=()=>{if(+$('view').value)$('layer').value=$('view').value;render()}
setInterval(()=>{if(playing&&rev){at=Math.min(at+2,600);$('seek').value=at;render();if(at>=600)stop()}},100)
$('pause').onclick=async()=>{try{S.paused=(await api(S.paused?'resume':'pause','')).paused;status()}catch(e){fail(e)}}
function highlight(){
 const i=Math.min(100,Math.max(1,parseInt(window.location?.hash.slice(1))||57))
 return review(i,({20:18,57:16,67:24,82:13.3,84:29.6})[i]??16)
}
window.addEventListener?.('hashchange',()=>{if(!S?.condition&&H?.length===100)highlight().catch(fail)})
async function sync(){
 S=off?{history:off.history,condition:null,index:0}:await api('state')
 H=S.history;status();totals()
 if(!S.condition)return highlight()
 live=S.series;Object.assign(live,await api('base/'+S.condition.round));render()
}
async function run(){
 plan=off?off.plan:await api('plan')
 if(off)$('csv').href='data:text/csv;base64,'+off.csv
 await sync()
 if(!S.condition)return
 view=await import('./camera.js');await view.setup()
 let lock=null
 async function keepDisplay(){
   if(!document.hidden&&S.condition&&!S.paused&&navigator.wakeLock&&(!lock||lock.released)){
    try{lock=await navigator.wakeLock.request('screen')}catch{}
   }
 }
 document.addEventListener('visibilitychange',keepDisplay)
 await keepDisplay()
 try{
 let last=0
 while(S.condition){
  if(S.paused){if(lock&&!lock.released)await lock.release();await new Promise(r=>setTimeout(r,750));await sync();continue}
  const c=S.condition
  if(c.round!==last){await keepDisplay();view.terrain(c.rough);view.light(c.light);last=c.round;status()}
  // Same scene and identical camera state produce the same JPEG. Each trial
  // still has its own detector call, tracker, scan, controller and physics.
  const rendered=new Map()
  const pics=await Promise.all(fresh.flatMap(a=>sc.map(s=>{
   const v=S.live[s][a],key=JSON.stringify([s,v.pose,v.guest,v.tree,v.travel])
   if(!rendered.has(key))rendered.set(key,view.snap(s,v))
   return rendered.get(key)
  })))
  const header=new Uint32Array([c.round,S.index,...pics.map(p=>p.size)])
  const z=await api('step',new Blob([header,...pics]))
  if(z.resync){await sync();continue}
  const data=z.tail||z.live
  for(const a of fresh)for(const s of sc)live[a][s].push(...data[s][a].rows)
  const opt=+$('view').value
  if(!rev&&opt)await Promise.all(sc.map(async(s,i)=>{
    const b=await createImageBitmap(pics[(opt-1)*3+i]),g=$('pic'+s).getContext('2d')
    if(!rev){g.fillStyle='#08121b';g.fillRect(0,0,640,400);g.drawImage(b,53.333,0,533.333,400);g.lineWidth=3;g.strokeStyle=colors[opt]
     for(const [x,y,r,d] of data[s][arms[opt]].boxes)g.strokeRect(53.333+x*5/6,y*5/6,(r-x)*5/6,(d-y)*5/6)}
    if(!rev&&$('adas').checked){
      g.save();g.translate(53.333,0);g.scale(5/6,5/6)
      cameraPlan(g,data[s][arms[opt]].rows[0][17]);g.restore()
    }
    b.close()
  }))
  if(!rev)render()
  S=z;if(z.last){H.push(z.last);totals();if(S.condition){live=await api('base/'+S.condition.round);for(const a of fresh)live[a]={cross:[],tree:[],twin:[]}}
   else if(!rev)await highlight()}
  status()
 }
 }finally{document.removeEventListener('visibilitychange',keepDisplay);if(lock&&!lock.released)await lock.release()}
}
function fail(e){
 $('status').textContent='หยุด · '+e.message;$('status').style.color='#ff7685';console.error(e)
 // A failed camera check resets only the unsaved trial. Rebuild the renderer
 // once for this seed, and leave the experiment stopped on repeat mismatch.
 if(!off && /^Camera mismatch #/.test(e.message) && S?.condition){
  const key='retry-'+S.condition.seed
  if(sessionStorage.getItem(key))return
  sessionStorage.setItem(key,'1')
  $('status').textContent='กำลังโหลดกล้องใหม่เพื่อตรวจซ้ำรอบ '+S.condition.round
  setTimeout(()=>location.reload(),1200)
 }
}
run().catch(fail)






