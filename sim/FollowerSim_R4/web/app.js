import * as world from './world.js'
const $=s=>document.getElementById(s),fmt=(x,n=2)=>x.toFixed(n),mute='—'
let defaults,p,run,A,now=2.8,playing=false,tab='control',busy=false,generation=0,timer,dirty=true
let live=false,images=[],abort,interrupted=false
const defs={
springs:[['rough','ความขรุขระสูงสุด',0,42,1,'mm'],['spring','ความแข็งสปริง',1800,7000,100,'N/m'],['damping','แรงหน่วงโช้ค',25,300,5,'N·s/m']],
control:[['gap','ระยะที่ต้องการ',.5,2.2,.05,'m'],['gain','แรงตอบสนองระยะ · Kp',.1,4,.1,''],['turn','แรงเลี้ยว · Bearing gain',.2,6,.1,''],['ff','ชดเชยความเร็ว · FF',0,2,.1,''],['speed','ความเร็วสูงสุด',.2,1.4,.05,'m/s'],['accel','อัตราเร่งล้อ',.2,2,.1,'m/s²'],['brake','ค่าหน่วงในสูตรเบรก',.3,2.5,.1,'m/s²']],
world:[['pace','ความเร็วคนเดิน',.2,1,.05,'m/s'],['delay','เวลาหน่วงเซนเซอร์',0,.6,.05,'s'],['noise','ส่วนเบี่ยงเบนระยะ',0,.1,.005,'m'],['mass','มวลตัวถัง',8,32,1,'kg'],['grip','สัมประสิทธิ์เสียดทาน',.15,1.2,.05,'']]}
function controls(){
 $('sliders').innerHTML=''
 for(let [k,label,min,max,step,unit] of defs[tab]){
  const d=document.createElement('div');d.className='control'
  d.innerHTML='<label for="'+k+'">'+label+'<output></output></label><input type="range" id="'+k+'" min="'+min+'" max="'+max+'" step="'+step+'" value="'+p[k]+'">'
  $('sliders').append(d)
  const show=()=>d.querySelector('output').textContent=fmt(p[k],step>=1?0:k==='noise'?3:2)+' '+unit
  show()
  $(k).oninput=()=>{p[k]=+$(k).value;show();schedule()}
 }
}
async function simulate(opt,scene=$('route').value){
 const res=await fetch('/simulate',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({scene,p:opt})})
 if(!res.ok)throw Error('จำลองไม่สำเร็จ')
 return res.json()
}
function status(wait){
 busy=!!wait;$('status').textContent=wait||'●  LOCAL SIM'
 for(const id of ['save','csv','pin','try','reset','loadBtn','full','demo'])$(id).disabled=busy
 $('restore').disabled=busy||!A;$('try').disabled=busy||!!run?.full
}
function set(r){
 run=r;p={...r.p};world.terrain(p.rough);world.route(r.frames);dirty=true;status('');score()
}
function fail(e){$('overlay').textContent='เปิดซิมไม่ได้ · '+e.message+' · ตรวจว่าเปิด Start.cmd ไว้แล้ว';console.error(e)}
function schedule(ms=220){
 const id=++generation;clearTimeout(timer);status('CALCULATING');$('note').textContent=''
 timer=setTimeout(async()=>{try{
  const r=await simulate(p)
  if(id===generation){set(r);$('overlay').textContent=''}
 }catch(e){if(id===generation)fail(e)}},ms)
}
function score(){
 const rows=[['RMSE (m)','rmse',3],['ระยะใกล้สุด (m)','minimum',2],['ในช่วง ±0.20 m','band',1,'%'],['ไม่มีกรอบคน (s)','lost',1],['ยุบ/ยืดสูงสุด (mm)','travel',1],['เอียงข้างสูงสุด (°)','roll',2]]
 $('scores').innerHTML='<table><tr><th>ตัวชี้วัด</th><th>รอบนี้</th><th>ค่า A</th></tr>'+rows.map(([l,k,n,u=''])=>'<tr><th>'+l+'</th><td>'+fmt(run.score[k],n)+u+'</td><td class="gold">'+(A?fmt(A.score[k],n)+u:mute)+'</td></tr>').join('')+'</table>'
 $('source').textContent=(run.demo?'ตัวอย่าง · ':'')+source(run)+(A?'  ·  A '+(A.full?'YOLO':'เร็ว'):'')
 $('source').style.color=run.full?'#58e1be':'#ffc778'
 $('keyA').textContent=A?'● ค่า A':''
 $('note').textContent=run.score.contact?'พบระยะสัมผัสในรอบนี้ ระบบจำลองหยุดสั่งล้อแล้ว':A?'เทียบกับ A ที่ระยะ '+fmt(A.p.gap)+' m · คนเดิน '+fmt(A.p.pace)+' m/s':'เก็บค่า A แล้วเลื่อนปรับเพื่อเทียบกราฟ'
}
function source(r){return (r.full?'YOLO '+r.score.hits+'/'+r.score.images:'โหมดเร็ว · จุดกลางจำลอง')+' · Fusion '+r.score.fused}
function chart(){
 const c=$('plot'),w=c.clientWidth,h=c.clientHeight,d=window.devicePixelRatio||1
 if(!w||!h)return
 if(c.width!==Math.round(w*d)||c.height!==Math.round(h*d)){c.width=Math.round(w*d);c.height=Math.round(h*d)}
 let ctx=c.getContext('2d');ctx.setTransform(d,0,0,d,0,0);ctx.clearRect(0,0,w,h)
 const all=[...run.frames,...(A?.frames||[])].map(f=>f[13]);all.push(run.p.gap)
 let lo=Math.floor((Math.min(...all)-.06)*4)/4,hi=Math.ceil((Math.max(...all)+.06)*4)/4
 const x=t=>34+(w-49)*t/30,y=v=>10+(h-30)*(hi-v)/(hi-lo)
 function line(a,b,c,d,col){ctx.strokeStyle=col;ctx.beginPath();ctx.moveTo(a,b);ctx.lineTo(c,d);ctx.stroke()}
 ctx.lineWidth=1;ctx.fillStyle='#96a9b5';ctx.font='11px Consolas'
 for(let j=0;j<=2;j++){let v=lo+(hi-lo)*j/2;line(34,y(v),w-15,y(v),'#304049');ctx.fillText(fmt(v),0,y(v)+4)}
 for(let j=0;j<=30;j+=5)ctx.fillText(j+'s',x(j)-7,h-3)
 ctx.setLineDash([5,5]);line(34,y(run.p.gap),w-15,y(run.p.gap),'#d7e0e5');ctx.setLineDash([])
 for(let r of [A,run])if(r){
  ctx.beginPath();ctx.strokeStyle=r===run?'#58e1be':'#ffbf6b';ctx.lineWidth=2
  for(let f of r.frames)ctx.lineTo(x(f[0]),y(f[13]))
  ctx.stroke()
 }
 ctx.lineWidth=1;line(x(now),6,x(now),h-18,'#ffffffa0')
 ctx.beginPath();ctx.arc(x(now),y(run.frames[Math.round(now*20)][13]),3.6,0,2*Math.PI);ctx.fillStyle='#fff';ctx.fill()
}
function display(){
 let idx=Math.min(599,Math.floor(now*20)),a=run.frames[idx],b=run.frames[idx+1],f=a.slice()
 for(let j=0;j<=21;j++)f[j]=a[j]+(b[j]-a[j])*(now*20-idx)
 for(let j of [25,26,27,28,29])f[j]=a[j]+(b[j]-a[j])*(now*20-idx)
 for(let j of [8,15]){const diff=b[j]-a[j];f[j]=a[j]+Math.atan2(Math.sin(diff),Math.cos(diff))*(now*20-idx)}
 if(now>=30)f=b
 world.draw(f);chart()
 $('susp').innerHTML='Δ โช้ค (mm)<br>L '+fmt(f[27],1)+'　R '+fmt(f[28],1)+'<br><span>Roll '+fmt(f[29],1)+'°</span>'
 $('vision').hidden=!run.full
 if(run.full){
  const i=Math.min(150,Math.floor(now*5)),img=run.images?.[i]
  if(img&&img.complete&&img.naturalWidth){
   const g=$('feed').getContext('2d');g.drawImage(img,0,0)
   g.lineWidth=4;g.strokeStyle=g.fillStyle='#53ffb9';g.font='bold 21px Consolas'
   for(let [x,y,x2,y2,c] of run.frames[i*4][34]||[]){g.strokeRect(x,y,x2-x,y2-y);g.fillText('person '+fmt(c/1000),x+3,Math.max(24,y+23))}
  }
  $('sense').textContent='YOLO '+fmt(f[31])+' · '+f[33]+' hits\n'+(f[23]!=null?'Fused '+fmt(f[23])+' m  P '+fmt(f[30]):'—')
 }
 $('range').textContent=fmt(f[13]);$('velocity').textContent=fmt(f[14]);$('angle').textContent=fmt(180*f[15]/Math.PI,1)
 $('mode').textContent=f[24];$('mode').style.color=['LOST','CONTACT'].includes(f[24])?'#ff8f73':''
 $('timeline').value=now;$('time').textContent=fmt(now)+' / 30 s'
}
function play(x){playing=x;$('play').textContent=playing?'Ⅱ':'▶';dirty=true}
let last=performance.now()
function frame(ts){
 if(playing){now=Math.min(30,now+(ts-last)*.001*+$('rate').value);if(now>=30)play(false);dirty=true}
 last=ts
 if(dirty&&run&&!live){display();dirty=false}
 requestAnimationFrame(frame)
}
function download(n,s,type){
 const a=document.createElement('a');a.href=URL.createObjectURL(new Blob([s],{type}));a.download='R4_'+run.scene+n;a.click();setTimeout(()=>URL.revokeObjectURL(a.href),3000)
}
async function demo(){
 const r=await (await fetch('/demo')).json()
 if(!r)return null
 r.images=await Promise.all(r.pics.map(async pic=>{const img=new Image();img.src='data:image/jpeg;base64,'+pic;await img.decode();return img}))
 delete r.pics;r.demo=true;return r
}
async function boot(){
 defaults=await (await fetch('/defaults')).json();p={...defaults}
 const [,r]=await Promise.all([world.load(),demo().then(x=>x||simulate(p))])
 set(r);controls();$('overlay').textContent=''
 $('demo').onclick=async()=>{
  const id=++generation;clearTimeout(timer);status('REPLAY')
  try{
   const r=await demo()
   if(id!==generation)return
   if(!r){status('');$('note').textContent='ยังไม่มีรอบตัวอย่าง กดรัน YOLO + LiDAR';return}
   $('route').value=r.scene;A=null;now=2.8;play(false);set(r);controls()
  }catch(e){status('');$('note').textContent='โหลดตัวอย่างไม่สำเร็จ'}
 }
 $('loadBtn').onclick=()=>$('loadFile').click()
 $('loadFile').onchange=async e=>{
  const file=e.target.files[0];if(!file)return
  e.target.value=''
  const id=++generation;clearTimeout(timer);status('LOADING')
  try{
   if(file.size>65536)throw Error()
   const obj=JSON.parse(await file.text())
   if(obj.simulationOnly!==true||!Array.from($('route').options).some(o=>o.value===obj.route))throw Error()
   const valid=v=>v&&Object.keys(v).length===Object.keys(defaults).length&&Object.values(defs).flat().every(([k,l,min,max,step])=>Number.isFinite(v[k])&&v[k]>=min&&v[k]<=max&&Math.abs(Math.round((v[k]-min)/step)-(v[k]-min)/step)<.00001)
   if(!valid(obj.settings)||(obj.baseline&&!valid(obj.baseline.settings)))throw Error()
   const r=await simulate(obj.settings,obj.route)
   const a=obj.baseline?await simulate(obj.baseline.settings,obj.route):null
   if(id!==generation)return
   $('route').value=obj.route;A=a;play(false);now=2.8;set(r);controls();$('overlay').textContent=''
   if(obj.mode==='YOLO'||obj.baseline?.mode==='YOLO')$('note').textContent='โหลดพารามิเตอร์แล้ว กดรัน YOLO เพื่อคำนวณจากภาพอีกครั้ง'
  }catch(err){if(id===generation){status('');$('note').textContent='เปิดไฟล์ไม่ได้ กรุณาใช้ JSON ที่บันทึกจาก Follower Lab R3 และตรวจว่าเซิร์ฟเวอร์ทำงานอยู่'}}
 }
 $('route').onchange=()=>{A=null;now=0;play(false);schedule(0)}
 $('reset').title='กลับโหมดเร็วและคืนค่าเริ่มต้น';$('reset').onclick=()=>{p={...defaults};controls();schedule(0)}
 $('pin').onclick=()=>{A=run;status('');score();dirty=true}
 $('restore').onclick=()=>{set(A);controls()}
 $('timeline').oninput=()=>{play(false);now=+$('timeline').value}
 $('again').onclick=()=>{play(false);now=0}
 $('play').onclick=()=>{if(now>=30)now=0;play(!playing)}
 $('save').onclick=()=>download('.json',JSON.stringify({simulationOnly:true,mode:run.full?'YOLO':'fast',controller:'1d8d22c3 / bearing',route:run.scene,settings:p,metrics:run.score,baseline:A?{mode:A.full?"YOLO":"fast",settings:A.p,metrics:A.score}:null},null,2),'application/json')
 $('csv').onclick=()=>download('.csv','t,x,y,z,qw,qx,qy,qz,yaw,person_x,person_y,heading,pace,gap_m,speed_mps,bearing_rad,cmd_v,cmd_w,left_rad,right_rad,left_set_mps,right_set_mps,seen,fused_range_m,state,armL_rad,armR_rad,travelL_mm,travelR_mm,roll_deg,p_fused,yolo_conf,new_fused,scan_hits\n'+run.frames.map(f=>f.slice(0,34).join(',')).join('\n'),'text/csv')
 $('scan').onclick=()=>{world.lidar($('scan').classList.toggle('on'));dirty=true}
 for(let b of document.querySelectorAll('[data-view]'))b.onclick=()=>{
  for(let j of document.querySelectorAll('[data-view]'))j.classList.toggle('on',j===b)
  world.camera(b.dataset.view);dirty=true;$('help').textContent={orbit:'ลากเพื่อหมุน · เลื่อนเพื่อซูม',shock:'โช้คหน้า · Δ จากจุดพัก',cam:'RGB · 70°',top:'มุมบน · +X'}[b.dataset.view]
 }
 for(let b of document.querySelectorAll('[data-tab]'))b.onclick=()=>{
  for(let j of document.querySelectorAll('[data-tab]'))j.classList.toggle('on',j===b)
  tab=b.dataset.tab;controls()
 }
 $('try').title='กดคืนค่าหรือเลื่อนสไลเดอร์เพื่อกลับโหมดเร็ว'
 $('try').onclick=async()=>{
  if(run.full){$('note').textContent='เลื่อนปรับค่าหรือกดคืนค่าเพื่อกลับโหมดเร็วก่อนจูน 8 ชุด';return}
  const id=++generation,start=run
  A=start;score();dirty=true
  let best=start
  const cost=r=>r.score.rmse+.1*r.score.lost+(r.score.contact?100:0)
  try{
   for(let [i,[gain,turn,ff,brake]] of [[.9,1.6,.4,.8],[1.5,2.5,.8,1.2],[2,3,.6,1.6],[2.8,3.6,1,2],[2.3,2,.3,1.6],[3,4,.7,2.4],[1.2,4,1.4,2],[3.6,5,1.2,1.4]].entries()){
    status('TEST '+(i+1)+' / 8')
    let alt=await simulate({...start.p,gain,turn,ff,brake})
    if(id!==generation)return
    if(cost(alt)<cost(best))best=alt
   }
   set(best);controls()
   $('note').textContent=(best.score.contact?'พบระยะสัมผัส · ':'')+'เทียบ 8 ชุดกับ A · RMSE '+fmt(start.score.rmse,3)+' → '+fmt(best.score.rmse,3)+' m · ให้คะแนนเสียเพิ่มเมื่อหลุดเป้าหรือชน'
  }catch(e){if(id===generation)fail(e)}
 }
 $('full').onclick=visionRun
 $('cancel').onclick=()=>{interrupted=true;abort?.abort()}
 new ResizeObserver(()=>dirty=true).observe($('stage'))
 requestAnimationFrame(frame)
}
async function visionRun(){
 if(busy||live)return
 play(false);live=true;interrupted=false;status('YOLO · START')
 abort=new AbortController()
 const elements=document.querySelectorAll('#sliders input,#tabs button,#route,#transport button,#transport input,#views button,#scan')
 for(const el of elements)el.disabled=true
 $('source').textContent='กำลังประมวลผล · กราฟแสดงรอบก่อนหน้า'
 $('cancel').hidden=false;$('vision').hidden=false;$('overlay').textContent=''
 const frames=[]
 try{
  const req=async(path,body,headers)=>{
   const res=await fetch(path,{method:'POST',headers,body,signal:abort.signal})
   const data=await res.json()
   if(!res.ok)throw Error(data.error)
   return data
  }
  let next=await req('/begin',JSON.stringify({scene:run.scene,p}),{'Content-Type':'application/json'}),dist=0
  const token=next.token
  for(let i=0;i<=150;i++){
   if(interrupted)throw Error('cancel')
   const r=next.pose
   $('status').textContent='YOLO '+(i+1)+' / 151'
   const blob=await world.capture(r,dist)
   dist+=.2*r[12]
   const img=new Image();const url=URL.createObjectURL(blob);img.src=url
   await img.decode();URL.revokeObjectURL(url);frames.push(img)
   world.preview($('feed'),[])
   $('sense').textContent=i?'t '+fmt(r[0],1)+' s · YOLO '+next.hits+'/'+i+' · Fusion '+next.fused:'โหลด YOLOv8n · OpenVINO CPU…'
   next=await req('/camera',blob,{'Content-Type':'image/jpeg','X-Run':token,'X-Step':String(i*4)})
   world.preview($('feed'),next.boxes||[])
   if(i%5===0)await new Promise(resolve=>requestAnimationFrame(resolve))
  }
  next.images=frames;now=2.8;set(next)
  $('note').textContent='ตรวจพบคน '+next.score.hits+'/151 ภาพ · Fusion '+next.score.fused+' ข้อความ · '+(next.score.contact?'พบระยะสัมผัส':'กด ▶ เพื่อดูผล')
 }catch(e){$('note').textContent=interrupted?'หยุดแล้ว · ใช้ผลรอบก่อนหน้า':'YOLO ไม่สำเร็จ · '+e.message}
 finally{
  for(const el of elements)el.disabled=false
  $('cancel').hidden=true;live=false;dirty=true;status('');$('source').textContent=source(run);$('try').disabled=run.full
 }
}
boot().catch(fail)
