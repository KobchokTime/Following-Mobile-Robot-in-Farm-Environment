const $=id=>document.getElementById(id),names={cross:'คนเดินตัดหน้า',twin:'เสื้อเหมือนกัน',tree:'เป้าหมายผ่านหลังต้นไม้'},sc=Object.keys(names)
const mint='#69e2bf',red='#ff7685',amber='#ecbc6a',color={T:mint,D:red,O:amber,'?':amber,'-':'#62778b'},fmt=x=>x.toFixed(2)
const offline=window.RECORD
let prior,middle,midFrames,plan,H,F,G,S,rev=0,saved,at=0,playing=false,t0,base,token=0,last=0,view
async function api(path,body){
 const r=await fetch('/'+path,body===undefined?{}:{method:'POST',headers:{'Content-Type':'application/octet-stream'},body})
 if(!r.ok)throw Error((await r.text()).slice(0,160))
 const d=await r.json();if(d.error)throw Error(d.error);return d
}
$('cards').innerHTML=sc.map((s,i)=>'<article id="'+s+'"><div class="row"><h2><i>0'+(i+1)+'</i>'+names[s]+'</h2><span class="state"></span></div><div class="cam"><canvas width="640" height="480"></canvas><b></b></div><div class="trackline" style="color:#f3bb71">H <canvas class="strip b" width="601" height="16"></canvas></div><div class="trackline" style="color:#87bcff">I <canvas class="strip mid" width="601" height="16"></canvas></div><div class="trackline good">J <canvas class="strip c" width="601" height="16"></canvas></div><div class="values"></div><div class="row sum"></div></article>').join('')
const sub=(s,k)=>$(s).querySelector(k)
const sum=(a,f)=>a.reduce((n,z)=>n+Number(f(z)),0)

function totals(){
 const n=H.length,b=prior.slice(0,n).flatMap(r=>Object.values(r)),c=H.flatMap(r=>Object.values(r))
 const both=(k,num=x=>x)=>[b,middle.slice(0,n).flatMap(r=>Object.values(r)),c].map(a=>num(sum(a,z=>z[k]))).join(' → ')
 $('stats').innerHTML=[['รอบเสร็จแล้ว',n+' / 100'],['ผ่านจาก '+n*3+' ครั้ง',both(0)],['ID switches',both(1)],['เวลาตามผิดคน (s)',both(4,fmt)],['เวลา LOST (s)',both(3,fmt)]].map(([k,v])=>'<div><label>'+k+'</label><b>'+v+'</b></div>').join('')
 const metric=(key,fn)=>[prior.slice(0,n),middle.slice(0,n),H].map(items=>n?fn(items.map(z=>+z.tree[key])):'—').join(' → ')
 const median=a=>{a.sort((x,y)=>x-y);return (a[(a.length-1)>>1]+a[a.length>>1])/2}
 const total=a=>sum(a,x=>x)
 $('treeStats').innerHTML='<b>ฉากต้นไม้ · H → I → J</b>'+[['HOLD ไกล (s)',8,a=>fmt(total(a))],['LOST (s)',3,a=>fmt(total(a))],['ในระยะ มัธยฐาน (%)',9,a=>fmt(median(a))],['RMSE มัธยฐาน (m)',6,a=>median(a).toFixed(3)],['กรอบซ้อน (รอบ)',10,total]].map(([k,key,fn])=>'<span>'+k+' <b>'+metric(key,fn)+'</b></span>').join('')
 let grid='<small>รอบ</small>'+Array.from({length:10},(_,i)=>'<small style="grid-column:span 10">'+(i*10+1)+'–'+(i*10+10)+'</small>').join('')
 for(const s of sc){
  const pair=k=>[prior.slice(0,n),middle.slice(0,n),H].map(a=>sum(a,z=>z[s][k])).join(' → ')
  sub(s,'.sum').innerHTML='<b>ผ่าน '+pair(0)+' / '+n+'</b><span>สลับ '+pair(1)+' ครั้ง</span>'
  const paired=fn=>[prior.slice(0,n),middle.slice(0,n),H].map(arr=>sum(arr,row=>fn(row[s][5]))).join(' → ')
  const identity=paired(reasons=>!reasons.some(k=>['end_id','wrong_id','id_coverage'].includes(k)))
  const end=paired(reasons=>!reasons.includes('end_id'))
  sub(s,'.sum').innerHTML+='<small style="width:100%">ผ่านเกณฑ์ตัวตน '+identity+'　·　จบที่คนเดิม '+end+'</small>'
  grid+='<small>'+({cross:'เดินตัดหน้า',twin:'เสื้อเหมือน',tree:'หลังต้นไม้'})[s]+'</small>'
  for(let j=1;j<=100;j++){
   const z=H[j-1]?.[s],o=prior[j-1][s],m=middle[j-1][s]
   grid+='<button data-j="'+j+'" class="'+(j===rev?'current':'')+'" '+(z?'style="background:'+(z[0]?(o[0]&&m[0]?'#7ab6ff':mint):(o[0]||m[0])?red:amber)+'" title="'+names[s]+' #'+j+' · '+[o,m,z].map((v,i)=>'HIJ'[i]+' '+(v[0]?'PASS':v[5].join(' / '))).join(' → ')+'"':'disabled')+'></button>'
  }
 }
 $('grid').innerHTML=grid
}
function map(g,f,fs,bs,ms){
 const m=ms.at(-1)
 g.fillStyle='#0a131d';g.fillRect(0,0,640,480)
 const b=bs.at(-1),lo=Math.min(m[5],b[5],f[5],f[8],f[10]),hi=Math.max(m[5],b[5],f[5],f[8],f[10])
 const scale=Math.min(94,465/Math.max(4.8,hi-lo),175/Math.max(1.5,Math.abs(m[6]),Math.abs(b[6]),Math.abs(f[6]),Math.abs(f[9]),Math.abs(f[11])))
 const X=x=>108+scale*(x-lo),Y=y=>240-scale*(y)
 g.fillStyle='#192d3b'
 for(let i=-5;i<=26;i++){g.fillRect(X(i),0,1,480);g.fillRect(0,Y(i),640,1)}
 for(const [i,col] of [[5,mint],[8,mint],[10,red]]){
  g.strokeStyle=col;g.globalAlpha=.5;g.lineWidth=3;g.beginPath()
  for(let p of fs)g.lineTo(X(p[i]),Y(p[i+1]))
  g.stroke();g.globalAlpha=1
 }
 function dot(x,y,r,c,label){
  g.fillStyle=c;g.beginPath();g.arc(X(x),Y(y),r*scale,0,7);g.fill()
  g.font='bold 20px Consolas';g.fillText(label,X(x)-20,Y(y)-r*scale-6)
 }
 if(f[12])dot(...f[12],amber,'TREE')
 dot(f[8],f[9],.2,mint,'TARGET');dot(f[10],f[11],.2,red,'OTHER')
 g.strokeStyle='#f3bb71';g.lineWidth=3;g.setLineDash([7,6]);g.beginPath();for(let p of bs)g.lineTo(X(p[5]),Y(p[6]));g.stroke();g.setLineDash([])
 g.strokeStyle='#87bcff';g.setLineDash([3,4]);g.beginPath();for(let p of ms)g.lineTo(X(p[5]),Y(p[6]));g.stroke();g.setLineDash([])
 function chassis(p,col,tag,offset){
  g.save();g.translate(X(p[5]),Y(p[6]));g.rotate(-p[7])
  g.fillStyle=col+'44';g.strokeStyle=p[14]?red:col;g.lineWidth=3
  g.fillRect(-scale*.25,-scale*.24,scale*.5,scale*.48)
  g.strokeRect(-scale*.25,-scale*.24,scale*.5,scale*.48)
  g.beginPath();g.moveTo(0,0);g.lineTo(scale*.35,0);g.stroke();g.restore()
  g.fillStyle=col;g.font='bold 20px Consolas';g.fillText(tag,X(p[5])+offset,Y(p[6])+scale*.36+20)
 }
 chassis(b,'#f3bb71','H',-26);chassis(m,'#87bcff','I',-5);chassis(f,mint,'J',16)
}

function trace(s,arm,a){
 const g=sub(s,'.'+arm).getContext('2d')
 g.clearRect(0,0,601,16)
 let prev='',sw=0,ok=0,bad=0,lost=0
 for(let j=0;j<a.length;j++){
  const f=a[j];g.fillStyle=color[f[3]];g.fillRect(j,0,1,16)
  if(j<a.length-1){ok+=f[3]==='T';bad+=f[3]==='D';lost+=f[2]==='LOST'}
  for(const id of f[13])if(id==='D'||id==='T'){if(prev==='T'&&id==='D')sw++;prev=id}
 }
 const f=a.at(-1)
 return [(arm==='b'?'H':arm==='mid'?'I':'J')+' · '+(({D:'OTHER',T:'T',O:'OBJ'})[f[3]] || f[3]),fmt(f[1])+' m',a.length>1?(ok*100/(a.length-1)).toFixed(1)+'%':'—',sw,fmt(bad/20)+' s',fmt(lost/20)+' s']
}
function render(){
 const c=rev?plan[rev-1]:S.condition
 if(!c)return
 $('bar').style.width=(H.length+(S.condition?S.index/601:0))+'%'
 for(const s of sc){
  const a=rev?saved[2][s].slice(0,at+1):F[s],f=a.at(-1)
  if(!f)continue
  const b=(rev?saved[0]:G)[s].slice(0,a.length)
  const m=(rev?saved[1]:midFrames)[s].slice(0,a.length)
  if(rev)map(sub(s,'.cam canvas').getContext('2d'),f,a,b,m)
  const u=sub(s,'.state')
  u.textContent=(f[14]?'OVERLAP J':m.at(-1)[14]?'OVERLAP I':b.at(-1)[14]?'OVERLAP H':f[15]==='search'?'SEARCH':f[2])+' / '+({T:'TARGET',D:'OTHER',O:'TREE','?':'UNCLEAR','-':'—'})[f[3]];u.style.color=(f[14]||m.at(-1)[14]||b.at(-1)[14])?red:color[f[3]]
  sub(s,'.cam b').textContent=(rev?'REPLAY':'J RGB')+'  #'+c.round+'   '+fmt(f[0])+' s'+(f[4]?'  BLOCKED':'')
  let left=trace(s,'b',b),mid=trace(s,'mid',m),right=trace(s,'c',a)
  let labels=['รุ่น · ID','ระยะเป้า','ถูกคน','สลับคน','ผิดคน','LOST','โหมด']
  const mode=x=>({camera_timeout:'NO RGB',scan_only:'LiDAR',joint:'RGB+LiDAR',covered:'BLOCKED',partial:'PARTIAL',search:'SEARCH',coast:'COAST',wait:'WAIT'})[x]||'—'
  const label=p=>p[16]?p[16].toUpperCase():mode(p[15])
  left.push(label(b.at(-1)));mid.push(label(m.at(-1)));right.push(label(f))
  const coverage=frames=>(100*sum(frames,p=>p[1]>=.899999999&&p[1]<=1.500000001)/frames.length).toFixed(2)+'%'
  labels.push('ในระยะ ≥85%');left.push(coverage(b));mid.push(coverage(m));right.push(coverage(a))
  const farHold=x=>fmt(sum(x.slice(0,-1),p=>p[2]==='HOLD'&&p[1]>1.500000001)/20)+' s'
  labels.push('HOLD ไกล');left.push(farHold(b));mid.push(farHold(m));right.push(farHold(a))
  if(s==='tree'){
   const dist=p=>{const [x,y,r]=p[12],u=x-p[5],v=y-p[6],ca=Math.cos(p[7]),sa=Math.sin(p[7]);return (100*(Math.hypot(Math.max(0,Math.abs(u*ca+v*sa)-.25),Math.max(0,Math.abs(v*ca-u*sa)-.24))-r)).toFixed(1)+' cm'}
   labels.push('ขอบถึงต้นไม้');left.push(dist(b.at(-1)));mid.push(dist(m.at(-1)));right.push(dist(f))
  }
  if(rev){
   labels.push('RMSE ทั้งรอบ','ผลรอบนี้')
   for(const [side,z] of [[left,prior[rev-1][s]],[mid,middle[rev-1][s]],[right,H[rev-1][s]]])side.push(z[6].toFixed(3)+' m',z[0]?'ผ่าน':z[5].includes('wrong_id')?'ผิดคน':'ไม่ผ่าน')
  }
  sub(s,'.values').innerHTML=labels.map((k,i)=>'<div>'+k+'<b>'+left[i]+'</b><b>'+mid[i]+'</b><b>'+right[i]+'</b></div>').join('')
 }
 const n=H.length+(S.condition?S.index/601:0)
 const eta=n>base+.2&&S.condition&&!S.paused?'　·　เหลือประมาณ '+Math.ceil((performance.now()-t0)/60000*(100-n)/(n-base))+' นาที':''
 $('detail').textContent=(rev?'ย้อนหลัง':'กำลังทดสอบ')+' รอบ '+c.round+'　·　seed '+c.seed+'　·　เดิน '+c.pace+' m/s　·　พื้น '+c.rough+' mm　·　แสง '+fmt(c.light*100)+'%　·　หน่วง '+Math.round(c.delay*1000)+' ms　·　noise '+fmt(c.noise*1000)+' mm'+eta
}
function status(){
 if(!S.condition&&H.length===100){
  $('highlights').hidden=false;$('highlights').style.display='flex'
  const end=a=>sum(a,v=>!v.tree[5].includes('end_id'))
  const overlap=a=>sum(a,v=>v.tree[5].includes('overlap'))
  $('outcome').textContent='ฉากต้นไม้ · จบที่คนเดิม '+end(prior)+' → '+end(middle)+' → '+end(H)+' รอบ จาก 100 รอบ　·　กรอบซ้อน '+overlap(prior)+' → '+overlap(middle)+' → '+overlap(H)+' รอบ'
 }
 $('status').textContent=!S.condition?'ครบ 300 ชุด':S.paused?'พักแล้ว':'● LIVE　รอบ '+S.condition.round+' / 100'
 $('pause').disabled=!S.condition;$('pause').textContent=S.paused?'ต่อ':'พัก'
}
function stop(){playing=false;$('play').textContent='เล่นย้อนหลัง'}
async function review(j,second){
 const id=++token;stop()
 const arr=offline?offline.frames[j-1]:await Promise.all([api('h/'+j),api('i/'+j),api('j/'+j)])
 if(id!==token)return
 saved=arr;rev=j;at=Math.round((second??(j===34?12:plan[j-1].event+.25))*20)
 $('seek').disabled=$('play').disabled=false;$('seek').value=at;totals();render()
}
$('grid').onclick=e=>{if(e.target.dataset.j)review(+e.target.dataset.j).catch(fail)}
for(const [k,i,t] of [['stall',11,25],['edge',20,17.6],['switch34',34,12],['zero',52,25],['recovered',57,16],['hold',67,30],['overlap',95,22]])$(k).onclick=()=>review(i,t).catch(fail)
$('seek').oninput=e=>{stop();at=+e.target.value;render()}
$('play').onclick=()=>{
 if(playing)return stop()
 playing=true;$('play').textContent='หยุดภาพ'
 if(at>=600)at=0
}
setInterval(()=>{if(playing&&rev){at=Math.min(600,at+2);$('seek').value=at;render();if(at===600)stop()}},100)
$('latest').onclick=()=>{
 if(!S.condition)return review(H.length).catch(fail)
 token++;stop();rev=0;$('seek').disabled=$('play').disabled=true;totals();render()
}
$('pause').onclick=async()=>{try{S.paused=(await api(S.paused?'resume':'pause','')).paused;status()}catch(e){fail(e)}}
async function sync(){
 S=offline?{history:offline.history,condition:null,index:0}:await api('state')
 H=S.history;F=S.series;base=H.length+S.index/601;t0=performance.now();last=0
 totals();status()
 if(!S.condition)return review(34)
 ;[G,midFrames]=await Promise.all([api('h/'+S.condition.round),api('i/'+S.condition.round)]);if(!rev)render()
}
async function draw(images,data){
 await Promise.all(sc.map(async(s,j)=>{
  const bitmap=await createImageBitmap(images[j]),g=sub(s,'.cam canvas').getContext('2d')
  if(!rev){
   g.drawImage(bitmap,0,0);g.strokeStyle=g.fillStyle='#a6d8ff';g.font='bold 23px Consolas';g.lineWidth=4
   for(const [i,[x,y,r,b,p]] of data[s].boxes.entries()){g.strokeRect(x,y,r-x,b-y);g.fillText('#'+(data[s].ids[i]||'?')+' '+fmt(p/1000),x+4,Math.max(27,y-4))}
  }
  bitmap.close()
 }))
}
async function run(){
 const baseline=offline||await api('base'); prior=baseline.H;middle=baseline.I;plan=baseline.plan
 if(offline)$('csv').href='data:text/csv;base64,'+offline.csv
 await sync()
 if(!S.condition)return
 $('status').textContent='โหลดกล้อง 3D'
 view=await import('./camera.js');await view.setup()
 while(S.condition){
  if(S.paused){await new Promise(r=>setTimeout(r,900));await sync();continue}
  const c=S.condition
  if(c.round!==last){view.terrain(c.rough);view.light(c.light);last=c.round;status()}
  const pics=await Promise.all(sc.map(s=>view.snap(s,S.live[s])))
  const header=new Uint32Array([c.round,S.index,...pics.map(p=>p.size)])
  const z=await api('step',new Blob([header,...pics]))
  if(z.resync){await sync();continue}
  const data=z.tail||z.live
  for(const s of sc)F[s].push(...data[s].rows)
  if(!rev){await draw(pics,data);render()}
  S=z
  if(z.last){
   H.push(z.last);totals();status();$('bar').style.width=H.length+'%'
   if(!S.condition&&!rev)await review(34)
   if(S.condition){F=Object.fromEntries(sc.map(s=>[s,[]]));[G,midFrames]=await Promise.all([api('h/'+S.condition.round),api('i/'+S.condition.round)])}
  }
 }
}
function fail(e){$('status').textContent='หยุด · '+e.message;$('status').style.color=red;console.error(e)}
run().catch(fail)

