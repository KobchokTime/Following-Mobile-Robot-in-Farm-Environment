const $=id=>document.getElementById(id)
const names={slalom:'เดินสลับซ้ายขวา',straight:'เดินตรง',stop:'หยุดแล้วเดินต่อ',bend:'เลี้ยว 53°',loss:'กล้องขาด 4 วิ'}
const reasons={band:'เวลาในเป้า',rmse:'RMSE',fusion:'ไม่มี fusion',contact:'ชนคน',incomplete:'ไม่ครบ'}
const num=(x,d=2)=>Number(x).toFixed(d).replace(/^-0\.0+$/,v=>v.slice(1))
const wait=t=>new Promise(resolve=>setTimeout(resolve,t))
let goals={gap:1.2,tol:.30,band:85,rmse:.26,rounds:6}
let scenes=Object.keys(names).slice(0,4), full=false
let info,world,current,shown,focus='slalom',history=[],active=false,paused=false,playing=false
let epoch=0,cursor=0,tab='latest',best=null,heading='',mode='orbit',lidar=true,lastRoute='',sequence=0
let lastStatus=['พร้อม',false]
const end=()=>Math.max(0,(shown?.frames[focus]?.length||1)-1)
const fast=()=>Number($('speed').value)
function status(msg,warn=false){
 if(active||tab==='latest'||warn)lastStatus=[msg,warn]
 $('status').textContent=msg;$('status').classList.toggle('warn',warn)
}
async function api(url,body){
 const r=await fetch('/'+url,body?{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)}:{})
 const a=await r.json()
 if(!r.ok)throw Error(a.error||r.statusText)
 return a
}
function error(e){
 active=paused=playing=false;epoch++;status('หยุดก่อนจบ',true)
 $('hint').textContent=e.message;controls()
}
function controls(){
 $('start').disabled=active||!info
 $('settings').disabled=!info||active
 $('pause').disabled=!active
 $('pause').textContent=paused?'▶　ต่อ':'Ⅱ　พัก'
 $('stop').disabled=!active
 $('play').disabled=active||!end()
 $('play').textContent=playing?'Ⅱ':'▶'
 $('seek').disabled=active||!end()
 $('ref').disabled=active||!info
 $('back').hidden=tab==='latest'
 $('export').disabled=!shown?.frames[focus]?.length
 for(let b of $('runs').querySelectorAll('button'))b.disabled=active
}
function setup(){
 $('choose').innerHTML=Object.entries(names).map(([id,name])=>'<label><input type="checkbox" value="'+id+'" '+(scenes.includes(id)?'checked':'')+'> '+name+'</label>').join('')
 for(let k in goals)$('g-'+k).value=goals[k]
 $('method').value=full?'full':'fast'
 $('dialog').showModal()
}
$('settings').onclick=setup
$('close').onclick=()=>$('dialog').close()
$('choose').onchange=()=>$('choose').firstChild.firstChild.setCustomValidity('')
$('form').onsubmit=e=>{
 e.preventDefault()
 const chosen=Array.from($('choose').querySelectorAll(':checked'),c=>c.value)
 if(!chosen.length){
   const c=$('choose').firstChild.firstChild;c.setCustomValidity('เลือกอย่างน้อยหนึ่งฉาก');c.reportValidity();return
 }
 scenes=chosen;full=$('method').value==='full'
 for(let k in goals)goals[k]=Number($('g-'+k).value)
 $('dialog').close();start()
}
function makeRound(meta){
 return {...meta,id:++sequence,scenes:[...scenes],full,goals:{...goals},frames:Object.fromEntries(scenes.map(s=>[s,[]])),dist:Object.fromEntries(scenes.map(s=>[s,0]))}
}
function show(r,type='latest',i=0){
 playing=false;tab=type;shown=r;cursor=Math.max(0,i)
 if(!r.scenes.includes(focus))focus=r.scenes[0]
 const p=r.p,g=r.goals
 $('goal').textContent=g?'เป้า '+num(g.gap)+' ± '+num(g.tol)+' m　·　อยู่ในช่วง ≥ '+g.band+'%　·　RMSE ≤ '+num(g.rmse)+' m　·　ไม่ชนคน':'ข้อมูลจำลองเดิม R4　·　ระยะเป้า '+num(p.gap)+' m　·　ไม่ได้ใช้ตัดสินชุดใหม่'
 $('round').textContent=g?'รอบ '+r.round+' / '+g.rounds:'R4 REPLAY'
 $('params').innerHTML=Object.entries({gain:'Linear Kp',turn:'Turn Kp',ff:'Feedforward',speed:'V max (m/s)',brake:'Decel (m/s²)',delay:'Latency (s)'}).map(([k,v])=>'<div>'+v+'<code>'+num(p[k])+'</code></div>').join('')
 $('mode').textContent=(r.full?'YOLOv8n จากภาพจำลอง':'จูนเร็ว · จุดตรวจจับจำลอง')+' + LiDAR　·　พื้น '+p.rough+' mm'
 if(r.sync?.lidar_edge_deg!=null)$('mode').textContent+=' · ขอบ '+r.sync.lidar_edge_deg+'° · รอ '+r.sync.lidar_track_after_s+' s · conf จริง 0.25 (โปรไฟล์ '+r.conf+')'
 $('count').textContent=r.scenes.length+(r.scenes.length===1?' SCENE':' SCENES')
 $('detail').hidden=r.scenes.length>2
 if(!active){
  if(type==='latest')status(...lastStatus)
  else status(type==='reference'?'ดูย้อนหลัง R4':'ดูย้อนหลัง · รอบ '+r.round)
 }
 $('cards').innerHTML=r.scenes.map((s,j)=>'<button class="card" data-id="'+s+'"><div><span class="num">0'+(j+1)+'</span>'+names[s]+'<span class="desc"></span></div><canvas></canvas><div class="mval"></div></button>').join('')
 for(const b of $('cards').children)b.onclick=()=>{focus=b.dataset.id;paint()}
 $('hint').textContent=''
 controls();paint()
}
function surface(canvas){
 const w=canvas.clientWidth,h=canvas.clientHeight,d=Math.min(2,devicePixelRatio||1)
 if(canvas.width!==Math.round(w*d)||canvas.height!==Math.round(h*d)){canvas.width=Math.round(w*d);canvas.height=Math.round(h*d)}
 const c=canvas.getContext('2d');c.setTransform(d,0,0,d,0,0);c.clearRect(0,0,w,h)
 return {c,w,h}
}
function chart(canvas,rows,i,mini){
 const {c,w,h}=surface(canvas),p=shown.p,g=shown.goals
 const left=mini?1:42,right=w-(mini?1:22),top=mini?3:14,bottom=h-(mini?3:26)
 const min=mini?Math.max(0,p.gap-.6):0,max=Math.max(p.gap+.65,...rows.map(r=>r[13]+.08)),hi=mini?max:Math.ceil(max*2)/2
 const x=j=>left+j*(right-left)/600,y=d=>bottom-(d-min)/(hi-min)*(bottom-top)
 if(g){c.fillStyle='#aef47119';c.fillRect(left,y(p.gap+g.tol),right-left,y(p.gap-g.tol)-y(p.gap+g.tol))}
 if(!mini){
  c.font='11px Consolas, monospace';c.textAlign='center';c.fillStyle='#9aa6b5'
  for(let j=0;j<=600;j+=100){
   c.fillText(j/20+'s',x(j),h-8);c.fillStyle='#ffffff0c';c.fillRect(x(j),top,1,bottom-top);c.fillStyle='#9aa6b5'
  }
  c.textAlign='right'
  for(let a=0;a<=hi;a+=hi>4?1:.5){
   c.fillText(num(a,1),left-8,y(a)+4);c.fillStyle='#ffffff12';c.fillRect(left,y(a),right-left,1);c.fillStyle='#9aa6b5'
  }
 }
 c.beginPath();c.strokeStyle='#afe674';c.setLineDash([4,4]);c.moveTo(left,y(p.gap));c.lineTo(right,y(p.gap));c.stroke();c.setLineDash([])
 if(!rows.length)return
 c.beginPath();c.strokeStyle='#72cbff';c.lineWidth=mini?1.4:2
 rows.forEach((r,j)=>c.lineTo(x(j),Math.max(top,Math.min(bottom,y(r[13])))));c.stroke()
 if(!mini){c.fillStyle='#e8f7ff60';c.fillRect(x(i),top,1,bottom-top)}
 c.fillStyle='#e5faff';c.beginPath();c.arc(x(i),Math.max(top,Math.min(bottom,y(rows[i][13]))),mini?2.4:3.6,0,7);c.fill()
}
function flat(rows,i,canvas=$('fallback')){
 const {w,h,c}=surface(canvas),r=rows[i],scale=Math.min(w,h)/Math.max(5,r[13]+2)
 c.save();c.translate(w/2,h/2);c.scale(scale,scale);c.translate(-(r[1]+r[9])/2,(r[2]+r[10])/2)
 c.strokeStyle='#34464a';c.lineWidth=.01
 for(let n=-25;n<=30;n++){c.beginPath();c.moveTo(n,-30);c.lineTo(n,30);c.moveTo(-30,n);c.lineTo(30,n);c.stroke()}
 for(let k of [1,9]){
  c.strokeStyle=k===1?'#73cbff':'#ffbf76';c.lineWidth=.026
  c.beginPath();for(let j=0;j<=i;j++)c.lineTo(rows[j][k],-rows[j][k+1]);c.stroke()
 }
 c.fillStyle='#f6ae64';c.beginPath();c.arc(r[9],-r[10],.19,0,7);c.fill()
 c.translate(r[1],-r[2]);c.rotate(-r[8]);c.fillStyle='#b2f46b';c.fillRect(-.26,-.235,.52,.47);c.fillStyle='#10260f';c.fillRect(.15,-.2,.06,.4)
 if(lidar){c.fillStyle='#64f2f0';for(let [j,d] of rows[i-i%2][35]||[]){let a=Math.PI-j*Math.PI/360;c.fillRect(.226+d*Math.cos(a),-d*Math.sin(a),.025,.025)}}
 c.restore()
}
function paint(){
 if(!shown)return
 const i=Math.min(end(),Math.floor(cursor)),rows=shown.frames[focus],r=rows[i],g=shown.goals
 $('sceneTitle').textContent='0'+(shown.scenes.indexOf(focus)+1)+'　'+names[focus]
 $('source').textContent=(active&&!paused?'LIVE':tab==='reference'?'R4 REPLAY':paused?'PAUSED':playing||tab==='replay'?'REPLAY':'SIM')+'  /  '+(world?'MuJoCo 3D':'2D MAP')+'  /  '+(shown.full?'YOLO':'CENTROID')
 $('time').textContent=num(i*.05).padStart(5,'0');$('seek').value=i
 $('summary').textContent=tab==='reference'?'R4 · ตรวจพบคน '+shown.score.hits+' / '+shown.score.images+' ภาพ · RMSE '+num(shown.score.rmse,3)+' m':shown.result?'ผ่าน '+shown.result.passed+' / '+shown.scenes.length+' ฉาก　·　RMSE สูงสุด '+num(shown.result.worst,3)+' m':paused?'พักการทดลอง':heading
 const subset=rows.slice(0,i+1),images=subset.filter((f,j)=>j%4===0)
 $('detect').textContent=(shown.full?'YOLO พบคน ':'พบจุดจำลอง ')+images.filter(f=>f[22]).length+' / '+images.length
 $('fusion').textContent='Fusion '+subset.filter(f=>f[32]).length+' เฟรม · '+(r?.[33]??0)+' rays'
 for(const b of $('cards').children){
  const s=b.dataset.id,a=shown.frames[s],v=a[i],result=shown.result?.results[s]
  b.classList.toggle('active',s===focus)
  const label=b.querySelector('.desc')
  const band=g&&v?100*a.slice(0,i+1).filter(f=>Math.abs(f[13]-g.gap)<=g.tol+1e-9).length/(i+1):0
  label.textContent=result?(result.passed?'ผ่าน · '+num(result.coverage,1)+'%':'ไม่ผ่าน · '+result.reasons.map(x=>reasons[x]).join(', ')):v?(g?'ในเป้า '+num(band,1)+'%':'YOLO + LiDAR'):'กำลังเตรียม'
  label.style.color=result?(result.passed?'var(--accent)':'var(--amber)'):''
  b.querySelector('.mval').innerHTML=(v?num(v[13]):'—')+'<span> m</span>'
  chart(b.querySelector('canvas'),active?a.slice(0,i+1):a,i,true)
 }
 chart($('chart'),active?subset:rows,i,false)
 $('rms').textContent=r?'RMSE '+num(Math.sqrt(rows.slice(0,i+1).reduce((a,f)=>a+(f[13]-shown.p.gap)**2,0)/(i+1)),3):'—'
 for(const [id,j] of [['gap',13],['velocity',14]])$(id).textContent=r?num(r[j]):'—'
 $('shock').textContent=r?num(r[27],1)+' / '+num(r[28],1):'—'
 $('state').textContent=r?r[24]:'—'
 if(!r){surface($('map'));return}
 if(!$('detail').hidden)flat(rows,i,$('map'))
 if(world){
  const key=shown.id+focus+rows.length
  if(lastRoute!==key){
   const tail=rows.at(-1)
   if(!tail[35]&&rows.length>=2){
    const extra=tail.slice();extra[35]=rows.at(-2)[35]
    world.route([...rows,extra])
   }else world.route(rows)
   lastRoute=key
  }
  world.draw(r)
 }else flat(rows,i)
}
function log(){
 $('runs').replaceChildren()
 if(!history.length)$('runs').textContent='ผลแต่ละรอบจะปรากฏเมื่อครบ 30 วินาทีในซิม'
 for(let r of history){
  const a=document.createElement('div'),v=r.result;a.className='row'
  a.innerHTML='<b>รอบ '+r.round+'</b><span class="'+(v.passed===r.scenes.length?'good':'warn')+'">'+v.passed+' / '+r.scenes.length+' ผ่าน</span><code>RMSE max '+num(v.worst,3)+'</code><code>Band min '+num(v.coverage,1)+'%</code><span>'+(r===best?'★ ดีที่สุด':'')+'</span><div class="grow"></div><button>ดูย้อนหลัง</button>'
  a.querySelector('button').onclick=()=>{show(r,'replay',0);togglePlay()};$('runs').append(a)
 }
 controls()
}
async function capture(r){
 const images={}
 for(const s of r.scenes){
  const jpg=await world.capture(r.poses[s],r.dist[s])
  images[s]=await new Promise((resolve,reject)=>{
   const reader=new FileReader()
   reader.onload=()=>resolve(reader.result.split(',')[1]);reader.onerror=reject;reader.readAsDataURL(jpg)
  })
 }
 return images
}
async function unpause(id){while(paused&&id===epoch)await wait(80);return id===epoch}
async function start(){
 if(active)return
 const id=++epoch
 try{
  active=true;playing=paused=false;history=[];best=null;focus=scenes.includes(focus)?focus:scenes[0]
  heading='กำลังเริ่มตัวจำลอง';status('กำลังเริ่ม');log();controls()
  $('hint').textContent=heading
  let meta=await api('start',{goals,scenes,full})
  while(await unpause(id)){
   const r=current=makeRound(meta)
   heading='กำลังรัน '+scenes.length+' ฉากพร้อมกัน'
   show(r);status('กำลังทดลอง')
   if(full&&r.round===1)$('hint').textContent='กำลังเตรียม YOLOv8n และภาพจากซิม'
   let step
   while(r.index<601){
    if(!await unpause(id))return
    const t=performance.now(),images=full?await capture(r):undefined
    if(!await unpause(id))return
    step=await api('step',{token:r.token,index:r.index,round:r.round,images})
    if(!await unpause(id))return
    $('hint').textContent=''
    const prev=r.index
    for(const s of scenes){
     const u=step.updates[s];r.frames[s].push(...u.rows);r.poses[s]=u.pose
     for(const f of u.rows)r.dist[s]+=f[12]*.05
    }
    r.index=step.index;controls()
    const duration=(r.index-prev)*50
    let elapsed=performance.now()-t
    while(elapsed*fast()<duration){
     if(!await unpause(id))return
     const now=performance.now()
     cursor=Math.min(end(),prev+Math.floor(elapsed*fast()/50));paint()
     await wait(Math.max(1,Math.min(48, duration/fast()-elapsed)-(performance.now()-now)))
     elapsed+=performance.now()-now
    }
    if(!await unpause(id))return
    cursor=end();paint()
   }
   r.result=step.result;history.push(r)
   best=[...history].sort((a,b)=>b.result.passed-a.result.passed||a.result.worst-b.result.worst||b.result.coverage-a.result.coverage)[0]
   log();paint()
   if(step.complete){
    active=paused=false
    const ok=r.result.passed===scenes.length
    status(ok?'ผ่านครบทุกฉาก':'ครบจำนวนรอบ · ยังไม่ผ่าน',!ok)
    controls();paint();return
   }
   meta=step.next;await wait(700)
  }
 }catch(e){if(id===epoch)error(e)}
}
$('start').onclick=start
$('stop').onclick=()=>{
 epoch++;active=paused=playing=false;heading='หยุดก่อนครบชุด · ไม่ตัดสินรอบที่ยังรันไม่จบ';status('หยุดแล้ว',true)
 $('hint').textContent='';controls();paint()
}
$('pause').onclick=()=>{paused=!paused;status(paused?'พักการทดลอง':'กำลังทดลอง');controls();paint()}
function togglePlay(){
 if(active)return
 playing=!playing
 if(playing&&cursor>=end())cursor=0
 controls();paint()
}
$('play').onclick=togglePlay
function scrub(i){
 if(active)return
 playing=false;cursor=Math.max(0,Math.min(end(),Math.round(i)));controls();paint()
}
$('seek').oninput=()=>scrub(+$('seek').value)
$('chart').onclick=e=>scrub(600*(e.offsetX-42)/($('chart').clientWidth-64))
let prevTime=0
function replay(t){
 if(playing){
  const old=Math.floor(cursor)
  cursor=Math.min(end(),cursor+Math.min(150,t-prevTime)/50*Math.min(10,fast()))
  if(cursor>=end()){playing=false;controls();paint()}
  if(Math.floor(cursor)!==old)paint()
 }
 prevTime=t;requestAnimationFrame(replay)
}
requestAnimationFrame(replay)
$('back').onclick=()=>{if(current)show(current,'latest',current.index-1)}
$('ref').onclick=async()=>{
 try{
  const id=epoch,a=await api('reference')
  if(active||id!==epoch)return
  show({id:++sequence,p:a.p,full:true,frames:{[a.scene]:a.frames},scenes:[a.scene],score:a.score},'reference',0)
  togglePlay()
 }catch(e){$('hint').textContent=e.message}
}
for(let b of document.querySelectorAll('[data-view]'))b.onclick=()=>{
 if(!world)return
 mode=b.dataset.view;world.camera(mode)
 for(let a of document.querySelectorAll('[data-view]'))a.classList.toggle('on',a===b)
 paint()
}
$('lidar').onclick=()=>{lidar=!lidar;world?.lidar(lidar);$('lidar').classList.toggle('on',lidar);paint()}
$('export').onclick=()=>{
 const pack=r=>({p:r.p,round:r.round,full:r.full,sync:r.sync,conf:r.conf,scenes:r.scenes,goals:r.goals,score:r.score,result:r.result,frames:r.frames})
 const data={app:info.app,exported:new Date().toISOString(),source:tab==='reference'?'R4 simulation reference':'R5 simulation',columns:info.columns,seed:42,dt:.05,
   runs:tab==='reference'?[pack(shown)]:[...history,...(current&&!history.includes(current)&&current.index?[current]:[])].map(pack)}
 const a=document.createElement('a');a.download='FollowerSim-'+Date.now()+'.json'
 a.href=URL.createObjectURL(new Blob([JSON.stringify(data)],{type:'application/json'}));a.click();setTimeout(()=>URL.revokeObjectURL(a.href),10000)
}
window.addEventListener('resize',()=>paint())
try{
 info=await api('info')
 try{
  const view=await import('./world.js')
  await view.load();view.terrain(info.p.rough);world=view
 }catch(e){
  console.warn('3D unavailable',e);$('scene').replaceChildren($('fallback'));$('fallback').hidden=false;$('full').disabled=true
  document.querySelector('.views').querySelectorAll('[data-view]').forEach(b=>{b.disabled=true;b.classList.toggle('on',b.dataset.view==='top')})
 }
 if(info.lab){
  if(!world)throw Error('YOLO Lab ต้องใช้ WebGL เพื่อเรนเดอร์ภาพจากกล้อง')
  full=true;scenes=Object.keys(names);goals.rounds=3;$('speed').value='1000'
  document.title='FollowerSim · YOLO Lab'
  document.querySelector('h1').textContent='ทดสอบ YOLO + LiDAR'
 }
 await start()
}catch(e){error(e)}
