const $=id=>document.getElementById(id),names={slalom:'สลับซ้ายขวา',straight:'เดินตรง',stop:'หยุดแล้วเดิน',bend:'เลี้ยว 53°',loss:'กล้องขาด 4 วิ'}
let page=-1,B,T,S,H,F,view,selected=null,started,initial,activeRound=0,renderAt=0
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
function chart(c,a,old){
 const g=c.getContext('2d'),w=c.width,h=c.height,high=Math.max(2.1,...old.map(v=>v+.1),...a.map(f=>f[1]+.1)),y=v=>h-6-(h-12)*v/high
 g.clearRect(0,0,w,h)
 g.fillStyle='#aff07621';g.fillRect(0,y(1.50),w,y(.9)-y(1.50))
 g.fillStyle='#ffffff18';for(let j=1;j<6;j++)g.fillRect(j*w/6,0,1,h)
 g.fillStyle='#aff07699';g.fillRect(0,y(1.2),w,1.5)
 g.beginPath();g.strokeStyle='#ffbf79';g.lineWidth=3;g.setLineDash([9,6]);old.forEach((v,j)=>g.lineTo(j*w/600,y(v)));g.stroke();g.setLineDash([])
 g.beginPath();g.strokeStyle='#72ceff';g.lineWidth=3
 a.forEach((r,j)=>g.lineTo(j*w/600,y(r[1])));g.stroke()
}
function live(){
 const c=S.condition||H.at(-1)?.condition
 if(!c)return
 const first=F.slalom.at(-1)
 $('now').textContent='รอบ '+c.round+' / 1000　·　'+num(first?.[0]||0)+' / 30 s'
 $('conditions').textContent='เดิน '+num(c.pace,3)+' m/s　 พื้น '+c.rough+' mm　 แสง '+num(c.light*100,1)+'%　 หน่วง '+Math.round(c.delay*1000)+' ms　 Noise '+num(c.noise*1000,1)+' mm'
 for(const s of S.scenes){
  const a=F[s],f=a.at(-1),card=$(s)
  if(!f)continue
  const rms=Math.sqrt(a.reduce((x,r)=>x+(r[1]-1.2)**2,0)/a.length),band=a.filter(r=>Math.abs(r[1]-1.2)<=.300000001).length/a.length
  card.querySelector('code').textContent=T[s].at(-1)[4]===f[4]?f[4]:T[s].at(-1)[4]+'→'+f[4]
  card.querySelector('.cam span').textContent=(f[3]?'YOLO':'NO BOX')+' · '+f[6]+' rays'
  const prev=T[s].slice(0,a.length),old=prev.map(v=>v[0]),rm=Math.sqrt(old.reduce((x,r)=>x+(r-1.2)**2,0)/old.length)
  const cov=old.filter(r=>Math.abs(r-1.2)<=.300000001).length/old.length
  const row=(label,x,y)=>'<div>'+label+'<b><u>'+x+'</u> → '+y+'</b></div>'
  card.querySelector('.info').innerHTML=row('ระยะ m',num(old.at(-1)),num(f[1]))+row('RMSE',num(rm,3),num(rms,3))+row('ในเป้า',pct(cov,1),pct(band,1))
  const ticks=Math.min(a.length,600)
  card.querySelector('.info').innerHTML+=row('LOST (s)',num(.05*prev.slice(0,ticks).filter(x=>x[1]).length),num(.05*a.slice(0,ticks).filter(x=>x[4]==='LOST').length))
  card.querySelector('.info').innerHTML+=row('มุมเป้า °',num(prev.at(-1)[2],1),num(f[7],1))
  card.querySelector('.info').innerHTML+=row('เร็ว m/s',num(prev.at(-1)[3]),num(f[2]))
  chart(card.querySelector('.graph'),a,old)
 }
 const done=H.length,delta=(done+(S.condition?S.index/601:0))-initial
 $('progress').style.width=(done+(S.condition?S.index/601:0))/10+'%'
 if(delta>.25&&!S.paused&&S.condition){
  const mins=(performance.now()-started)/60000/delta*(1000-initial-delta)
  $('eta').textContent=mins>=60?Math.floor(mins/60)+' ชม. '+Math.ceil(mins%60)+' นาที':mins>=1?Math.ceil(mins)+' นาที':'< 1 นาที'
 }
}
function detail(){
 const [s,j]=selected||['slalom',H.length-1],v=H[j]
 if(!v)return
 const r=v.scores[s],p=v.condition,o=B[j].scores[s]
 $('inspect').textContent='รอบ '+(j+1)+' · '+names[s]+' · '+(o.passed?'ผ่าน':'ไม่ผ่าน')+' → '+(r.passed?'ผ่าน':'ไม่ผ่าน '+r.reasons.join(', '))+' · RMSE '+num(o.rmse,3)+' → '+num(r.rmse,3)+' m · ในเป้า '+num(o.coverage,1)+' → '+num(r.coverage,1)+'% · LOST '+num(o.lost_s)+' → '+num(r.lost_s)+' s · YOLO '+r.hits+'/151 · '+num(p.pace,3)+' m/s · '+p.rough+' mm · '+Math.round(p.light*100)+'% · '+Math.round(p.delay*1000)+' ms · '+num(p.noise*1000,1)+' mm'
}
function totals(){
 const n=H.length,v=H.reduce((m,h)=>m+h.passed,0),k=H.filter(h=>h.passed===5).length
 $('runs').textContent=n+' / 1000';$('tests').textContent=n*5+' / 5000'
 const old=B.slice(0,n),prev=old.reduce((x,h)=>x+h.passed,0),all=old.filter(h=>h.passed===5).length
 $('pass').textContent=prev+' → '+v+' ('+pct(v,n*5)+')';$('all').textContent=all+' → '+k+' / '+n
 const start=page<0?Math.min(9,Math.floor(n/100))*100:page*100
 $('block').value=page
 let html='<small>ฉาก / รอบ</small>'
 for(let j=0;j<10;j++)html+='<small style="grid-column:span 10">'+(start+j*10+1)+'–'+(start+j*10+10)+'</small>'
 for(const s of S.scenes){
  const count=H.filter(h=>h.scores[s].passed).length
  const before=old.filter(h=>h.scores[s].passed).length
  $(s).querySelector('.summary').innerHTML='ผ่าน '+before+' → '+count+' / '+n+'<span class="'+(count<before?'bad':'good')+'">'+(count>=before?'+':'')+(count-before)+'</span>'
  html+='<div>'+names[s]+'</div>'
  for(let j=start;j<start+100;j++){
   const r=H[j]?.scores[s],o=B[j]?.scores[s]
   html+='<button class="cell '+(r?(r.passed?(o.passed?'both':'yes'):(o.passed?'no':'neither')):j===n?'live':'')+'" data-s="'+s+'" data-j="'+j+'" '+(!r?'disabled':'')+' title="'+names[s]+' #'+(j+1)+(r?' · RMSE '+num(r.rmse,3)+' m · '+num(r.coverage,1)+'%':'')+'"></button>'
  }
 }
 const lost=rows=>rows.flatMap(r=>Object.values(r.scores)).filter(x=>x.lost_s>0).length
 const rough=rows=>rows.filter(r=>r.condition.rough>=32),total=rows=>rows.reduce((v,r)=>v+r.passed,0)
 const secs=rows=>num(rows.flatMap(r=>Object.values(r.scores)).reduce((a,z)=>a+z.lost_s,0))
 $('trackingSummary').textContent='เวลา LOST '+secs(old)+' → '+secs(H)+' s　·　เคยขึ้น LOST รวม '+lost(old)+' → '+lost(H)+' คู่　·　พื้น ≥ 32 mm ผ่าน '+total(rough(old))+' → '+total(rough(H))+' / '+rough(H).length*5+' คู่'
 $('grid').innerHTML=html;detail()
}
$('grid').onclick=e=>{const b=e.target.dataset;if(b.s&&+b.j<H.length){page=Math.floor(+b.j/100);$('block').value=page;selected=[b.s,+b.j];detail()}}
$('latest').onclick=()=>{selected=null;page=-1;totals()}
$('block').onchange=e=>{page=+e.target.value;selected=page<0||page*100>=H.length?null:['slalom',page*100];totals()}
function status(){
 $('pause').disabled=!S.condition
 $('pause').textContent=S.paused?'▶ ต่อ':'Ⅱ พัก'
 $('status').textContent=!S.condition?'ครบ 5,000 คู่':S.paused?'พักแล้ว':'● LIVE　YOLO + LiDAR'
 if(!S.condition){$('eta').textContent='เสร็จแล้ว';$('note').textContent='ผลครบแล้ว · เลือกช่องสีเพื่อดูรายละเอียด หรือดาวน์โหลด CSV'}
}
$('pause').onclick=async()=>{
 $('pause').disabled=true
 try{const z=await api(S.paused?'resume':'pause','');S.paused=z.paused;status()}catch(e){fail(e)}
}
async function sync(){
 S=await api('state');H=S.history.map(x=>x.B);B=S.history.map(x=>x.A);F=S.series;T=S.old
 if(!S.condition){const z=await api('final');F=z.series;T=z.old}
 initial=H.length+(S.condition?S.index/601:0);started=performance.now()
 activeRound=0;cards();totals();live();status();if(!S.condition)document.querySelectorAll('.cam').forEach(el=>el.hidden=true)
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
 if(!view){const v=await import('./camera.js');await v.load();view=v}
 while(S.condition){
  if(S.paused){await pause(700);await sync();continue}
  const c=S.condition
  if(activeRound!==c.round){
   activeRound=c.round;view.terrain(c.rough);view.illumination(c.light);status()
  }
  const cache=new Map(),images={},list=[]
  function shot(pose,travel){
   const key=JSON.stringify([pose,travel])
   if(!cache.has(key))cache.set(key,view.capture(pose,travel))
   return cache.get(key)
  }
  const captures=S.scenes.map(s=>{const x=S.live[s];return [shot(x.A,x.travel),shot(x.B,x.travel)]})
  for(const [j,[p,q]] of captures.entries()){
   const a=await p,b=await q
   images[S.scenes[j]]=b
   list.push(new Blob([new Uint32Array([a.size]),a,...(p===q?[]:[b])]))
  }
  const header=new Uint32Array([c.round,S.index,...list.map(im=>im.size)])
  const z=await api('step',new Blob([header,...list]))
  if(z.resync){await sync();continue}
  const data=z.tail||z.live
  for(const s of S.scenes){F[s].push(...data[s].rows);T[s].push(...data[s].old)}
  if(z.last){H.push(z.last.B);B.push(z.last.A)}
  S=z
  if(z.last||performance.now()-renderAt>115){
   renderAt=performance.now()
   await draw(images,data)
   if(z.last){const next=S.condition;S.condition=null;live();S.condition=next;totals();status();if(next){F=Object.fromEntries(S.scenes.map(s=>[s,[]]));T=Object.fromEntries(S.scenes.map(s=>[s,[]]))}}
   else live()
  }
 }
}
function fail(e){$('status').textContent='หยุด · '+e.message;$('status').className='bad';$('note').textContent='ผลรอบที่จบแล้วบันทึกไว้ · โหลดหน้าใหม่เพื่อเชื่อมต่ออีกครั้ง';console.error(e)}
run().catch(fail)
