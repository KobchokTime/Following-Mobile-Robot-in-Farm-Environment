const $=id=>document.getElementById(id),names={slalom:'สลับซ้ายขวา',straight:'เดินตรง',stop:'หยุดแล้วเดิน',bend:'เลี้ยว 53°',loss:'กล้องขาด 4 วิ'}
let S,H,F,view,selected=null,started,initial,activeRound=0,renderAt=0
const pct=(n,d)=>d?(100*n/d).toFixed(1)+'%':'—',num=(n,d=2)=>n.toFixed(d)
const pause=t=>new Promise(r=>setTimeout(r,t))
async function api(name,body){
 const r=await fetch('/'+name,body===undefined?{}:{method:'POST',headers:{'Content-Type':'application/octet-stream'},body})
 if(!r.ok)throw Error((await r.text()).slice(0,180))
 const a=await r.json()
 if(a.error)throw Error(a.error)
 return a
}
function cards(){
 $('cards').innerHTML=S.scenes.map((s,j)=>'<article id="'+s+'"><div class="line"><span class="num">0'+(j+1)+'</span><b>'+names[s]+'</b><i></i><code></code></div><div class="cam"><canvas width="640" height="480"></canvas><span>RGB</span></div><canvas class="graph" width="480" height="116"></canvas><div class="info"></div><div class="summary"></div></article>').join('')
}
function chart(c,a){
 const g=c.getContext('2d'),w=c.width,h=c.height,high=Math.max(2.1,...a.map(f=>f[1]+.1)),y=v=>h-6-(h-12)*v/high
 g.clearRect(0,0,w,h)
 g.fillStyle='#aff07621';g.fillRect(0,y(1.50),w,y(.9)-y(1.50))
 g.fillStyle='#ffffff18';for(let j=1;j<6;j++)g.fillRect(j*w/6,0,1,h)
 g.fillStyle='#aff07699';g.fillRect(0,y(1.2),w,1.5)
 g.beginPath();g.strokeStyle='#72ceff';g.lineWidth=3
 a.forEach((r,j)=>g.lineTo(j*w/600,y(r[1])));g.stroke()
}
function live(){
 const c=S.condition||H.at(-1)?.condition
 if(!c)return
 const first=F.slalom.at(-1)
 $('now').textContent='รอบ '+c.round+' / 100　·　'+num(first?.[0]||0)+' / 30 s'
 $('conditions').textContent='เดิน '+num(c.pace,3)+' m/s　 พื้น '+c.rough+' mm　 แสง '+num(c.light*100,1)+'%　 หน่วง '+Math.round(c.delay*1000)+' ms　 Noise '+num(c.noise*1000,1)+' mm'
 for(const s of S.scenes){
  const a=F[s],f=a.at(-1),card=$(s)
  if(!f)continue
  const rms=Math.sqrt(a.reduce((x,r)=>x+(r[1]-1.2)**2,0)/a.length),band=a.filter(r=>Math.abs(r[1]-1.2)<=.300000001).length/a.length
  card.querySelector('code').textContent=f[4]
  card.querySelector('.cam span').textContent=(f[3]?'YOLO':'NO BOX')+' · '+f[6]+' rays'
  card.querySelector('.info').innerHTML=' <div>ระยะ (m)<b>'+num(f[1])+'</b></div><div>ความเร็ว (m/s)<b>'+num(f[2])+'</b></div><div>RMSE (m)<b class="'+(rms>.26?'bad':'')+'">'+num(rms,3)+'</b></div><div>ในช่วงเป้า<b class="'+(band<.85?'bad':'')+'">'+pct(band,1)+'</b></div>'
  chart(card.querySelector('.graph'),a)
 }
 const done=H.length,delta=(done+(S.condition?S.index/601:0))-initial
 $('progress').style.width=(done+(S.condition?S.index/601:0))+'%'
 if(delta>.25&&!S.paused&&S.condition){
  const mins=(performance.now()-started)/60000/delta*(100-initial-delta)
  $('eta').textContent=mins>=1?Math.ceil(mins)+' นาที':'< 1 นาที'
 }
}
function detail(){
 const [s,j]=selected||['slalom',H.length-1],v=H[j]
 if(!v)return
 const r=v.scores[s],p=v.condition
 $('inspect').textContent='รอบ '+(j+1)+' · '+names[s]+' · '+(r.passed?'ผ่าน':'ไม่ผ่าน '+r.reasons.join(', '))+' · RMSE '+num(r.rmse,3)+' m · ในเป้า '+num(r.coverage,1)+'% · YOLO '+r.hits+'/151 · '+num(p.pace,3)+' m/s · '+p.rough+' mm · '+Math.round(p.light*100)+'% · '+Math.round(p.delay*1000)+' ms · '+num(p.noise*1000,1)+' mm'
}
function totals(){
 const n=H.length,v=H.reduce((m,h)=>m+h.passed,0),k=H.filter(h=>h.passed===5).length
 $('runs').textContent=n+' / 100';$('tests').textContent=n*5+' / 500'
 $('pass').textContent=v+' · '+pct(v,n*5);$('all').textContent=k+' · '+pct(k,n)
 let html='<small>ฉาก / รอบ</small>'
 for(let j=0;j<10;j++)html+='<small style="grid-column:span 10">'+(j*10+1)+'–'+(j*10+10)+'</small>'
 for(const s of S.scenes){
  const count=H.filter(h=>h.scores[s].passed).length
  $(s).querySelector('.summary').innerHTML='ผ่าน '+count+' / '+n+' <span class="good">'+pct(count,n)+'</span>'
  html+='<div>'+names[s]+'</div>'
  for(let j=0;j<100;j++){
   const r=H[j]?.scores[s]
   html+='<button class="cell '+(r?(r.passed?'yes':'no'):j===n?'live':'')+'" data-s="'+s+'" data-j="'+j+'" '+(!r?'disabled':'')+' title="'+names[s]+' #'+(j+1)+(r?' · RMSE '+num(r.rmse,3)+' m · '+num(r.coverage,1)+'%':'')+'"></button>'
  }
 }
 $('grid').innerHTML=html;detail()
}
$('grid').onclick=e=>{const b=e.target.dataset;if(b.s){selected=[b.s,+b.j];detail()}}
$('latest').onclick=()=>{selected=null;detail()}
function status(){
 $('pause').disabled=!S.condition
 $('pause').textContent=S.paused?'▶ ต่อ':'Ⅱ พัก'
 $('status').textContent=!S.condition?'เสร็จครบ 500 การทดลอง':S.paused?'พักแล้ว':'● LIVE　YOLO + LiDAR'
 if(!S.condition){$('eta').textContent='เสร็จแล้ว';$('note').textContent='ผลครบแล้ว · เลือกช่องสีเพื่อดูรายละเอียด หรือดาวน์โหลด CSV'}
}
$('pause').onclick=async()=>{
 $('pause').disabled=true
 try{const z=await api(S.paused?'resume':'pause','');S.paused=z.paused;status()}catch(e){fail(e)}
}
async function sync(){
 S=await api('state');H=S.history;F=S.series
 initial=H.length+(S.condition?S.index/601:0);started=performance.now()
 activeRound=0;cards();totals();live();status()
}
async function draw(images,data){
 await Promise.all(S.scenes.map(async s=>{
  const bitmap=await createImageBitmap(images[s]),g=$(s).querySelector('.cam canvas').getContext('2d')
  g.drawImage(bitmap,0,0);bitmap.close()
  if(s==='loss'&&data[s].rows[0][0]>=10&&data[s].rows[0][0]<14){
   g.fillStyle='#111922c9';g.fillRect(0,0,640,480);g.fillStyle='#ffbb87';g.font='bold 32px sans-serif';g.fillText('CAMERA MASKED',165,245)
  }
  g.strokeStyle=g.fillStyle='#aaff63';g.lineWidth=5;g.font='bold 26px monospace'
  for(const [x,y,x2,y2,conf] of data[s].boxes){
    g.strokeRect(x,y,x2-x,y2-y);g.fillText('person '+num(conf/1000),x+3,Math.max(28,y-6))
  }
 }))
}
async function run(){
 await sync()
 if(!S.condition)return
 $('status').textContent='โหลดกล้อง 3D'
 view=await import('./camera.js');await view.load()
 while(S.condition){
  if(S.paused){await pause(700);await sync();continue}
  const c=S.condition
  if(activeRound!==c.round){
   activeRound=c.round;view.terrain(c.rough);view.illumination(c.light);status()
  }
  const cache=new Map(),images={}
  for(const s of S.scenes){
   const {pose,travel}=S.live[s],key=JSON.stringify([pose,travel])
   if(!cache.has(key))cache.set(key,view.capture(pose,travel))
   images[s]=cache.get(key)
  }
  await Promise.all(S.scenes.map(async s=>{images[s]=await images[s]}))
  const list=Object.values(images),header=new Uint32Array([c.round,S.index,...list.map(im=>im.size)])
  const z=await api('step',new Blob([header,...list]))
  if(z.resync){await sync();continue}
  const data=z.tail||z.live
  for(const s of S.scenes)F[s].push(...data[s].rows)
  if(z.last)H.push(z.last)
  S=z
  if(z.last||performance.now()-renderAt>115){
   renderAt=performance.now()
   await draw(images,data)
   if(z.last){const next=S.condition;S.condition=null;live();S.condition=next;totals();status();if(next)F=Object.fromEntries(S.scenes.map(s=>[s,[]]))}
   else live()
  }
 }
}
function fail(e){$('status').textContent='หยุด · '+e.message;$('status').className='bad';$('note').textContent='ผลที่จบรอบแล้วถูกบันทึกไว้ · โหลดหน้าใหม่เพื่อเชื่อมต่ออีกครั้ง';console.error(e)}
run().catch(fail)
