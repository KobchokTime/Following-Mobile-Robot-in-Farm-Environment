const $=id=>document.getElementById(id),names={cross:'คนเดินตัดหน้า',twin:'เสื้อเหมือนกัน',tree:'เป้าหมายผ่านหลังต้นไม้'},sc=Object.keys(names)
const mint='#69e2bf',red='#ff7685',amber='#ecbc6a',color={T:mint,D:red,O:amber,'?':amber,'-':'#62778b'},fmt=x=>x.toFixed(2)
const offline=window.RECORD
let S,H,F,view,rev=0,saved,at=0,playing=false,t0,base,token=0,last=0
async function api(path,body){
 const r=await fetch('/'+path,body===undefined?{}:{method:'POST',headers:{'Content-Type':'application/octet-stream'},body})
 if(!r.ok)throw Error((await r.text()).slice(0,160))
 const d=await r.json();if(d.error)throw Error(d.error);return d
}
$('cards').innerHTML=sc.map((s,i)=>'<article id="'+s+'"><div class="row"><h2><i>0'+(i+1)+'</i>'+names[s]+'</h2><span class="state"></span></div><div class="cam"><canvas width="640" height="480"></canvas><b></b></div><canvas class="strip" width="601" height="16"></canvas><div class="values"></div><div class="row sum"></div></article>').join('')
const sub=(s,k)=>$(s).querySelector(k)
const sum=(a,f)=>a.reduce((n,z)=>n+Number(f(z)),0)
function totals(){
 let n=H.length,all=H.flatMap(r=>Object.values(r.scores))
 $('stats').innerHTML=[['รอบเสร็จแล้ว',n+' / 100'],['การทดลอง',3*n+' / 300'],['ผ่านรวม',sum(all,z=>z.passed)+' / '+3*n],['เคยตามผิดคน',sum(all,z=>z.wrong)+' / '+3*n],['ID switches',sum(all,z=>z.switches)],['เวลา LOST รวม',fmt(sum(all,z=>z.lost_s))+' s']].map(([k,v])=>'<div><label>'+k+'</label><b>'+v+'</b></div>').join('')
 let grid='<small>รอบ</small>'+Array.from({length:10},(_,i)=>'<small style="grid-column:span 10">'+(i*10+1)+'–'+(i*10+10)+'</small>').join('')
 for(const s of sc){
  const a=H.map(r=>r.scores[s])
  sub(s,'.sum').innerHTML='<b class="good">ผ่าน '+sum(a,z=>z.passed)+' / '+n+'</b><span>สลับ '+sum(a,z=>z.switches)+' ครั้ง</span><span>LOST '+fmt(sum(a,z=>z.lost_s))+' s</span>'
  grid+='<small>'+({cross:'เดินตัดหน้า',twin:'เสื้อเหมือน',tree:'หลังต้นไม้'})[s]+'</small>'
  for(let j=1;j<=100;j++){
   const z=a[j-1]
   grid+='<button data-j="'+j+'" class="'+(j===rev?'current':'')+'" '+(z?'style="background:'+(z.wrong?red:z.passed?mint:amber)+'" title="'+names[s]+' #'+j+' · '+(z.passed?'PASS':z.reasons.join(' / '))+'"':'disabled')+'></button>'
  }
 }
 $('grid').innerHTML=grid
}
function map(g,f,fs){
 g.fillStyle='#0a131d';g.fillRect(0,0,640,480)
 const scale=Math.min(98,465/Math.max(4.8,Math.hypot(f[8]-f[5],f[9]-f[6]),Math.hypot(f[10]-f[5],f[11]-f[6])))
 const X=x=>108+scale*(x-f[5]),Y=y=>240-scale*(y-f[6])
 g.fillStyle='#192d3b'
 for(let i=-5;i<=26;i++){g.fillRect(X(i),0,1,480);g.fillRect(0,Y(i),640,1)}
 for(const [i,col] of [[5,'#77bfff'],[8,mint],[10,red]]){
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
 dot(f[5],f[6],.22,'#77bfff','BOT')
 g.strokeStyle='#bde3ff';g.lineWidth=4;g.beginPath();g.moveTo(108,240);g.lineTo(108+scale*.4*Math.cos(f[7]),240-scale*.4*Math.sin(f[7]));g.stroke()
}
function render(){
 const c=rev?H[rev-1].condition:S.condition||H.at(-1)?.condition
 if(!c)return
 $('bar').style.width=(H.length+(S.condition?S.index/601:0))+'%'
 for(const s of sc){
  const a=rev?saved[s].slice(0,at+1):F[s],f=a.at(-1)
  if(!f)continue
  if(rev)map(sub(s,'.cam canvas').getContext('2d'),f,a)
  const u=sub(s,'.state')
  u.textContent=f[2]+' / '+({T:'TARGET',D:'OTHER',O:'TREE','?':'UNCLEAR','-':'—'})[f[3]];u.style.color=color[f[3]]
  sub(s,'.cam b').textContent=(rev?'REPLAY':'RGB')+'  #'+c.round+'   '+fmt(f[0])+' s'+(f[4]?'  BLOCKED':'')
  const g=sub(s,'.strip').getContext('2d')
  g.clearRect(0,0,601,16)
  let prev='',sw=0,ok=0,bad=0
  for(let j=0;j<a.length;j++){
   let p=a[j];g.fillStyle=color[p[3]];g.fillRect(j,1,1,14)
  if(j<a.length-1){ok+=p[3]==='T';bad+=p[3]==='D'}
   for(let id of p[13])if(id==='D'||id==='T'){if(prev==='T'&&id==='D')sw++;prev=id}
  }
  const z=rev?H[rev-1].scores[s]:null
  sub(s,'.values').innerHTML=[['ระยะเป้า',fmt(f[1])+' m'],['ถูกคน',a.length>1?(ok*100/(a.length-1)).toFixed(1)+'%':'—'],['ผิดคน',fmt(bad/20)+' s'],['สลับคน',sw],...(z?[['ผลรอบนี้',z.passed?'ผ่าน':z.wrong?'ผิดคน':'ไม่ผ่าน'],['LOST ทั้งรอบ',fmt(z.lost_s)+' s']]:[])].map(([k,v])=>'<div>'+k+'<b>'+v+'</b></div>').join('')
 }
 const n=H.length+(S.condition?S.index/601:0)
 const eta=n>base+.2&&S.condition&&!S.paused?'　·　เหลือประมาณ '+Math.ceil((performance.now()-t0)/60000*(100-n)/(n-base))+' นาที':''
 $('detail').textContent=(rev?'ย้อนหลัง':'กำลังทดสอบ')+' รอบ '+c.round+'　·　seed '+c.seed+'　·　เดิน '+c.pace+' m/s　·　พื้น '+c.rough+' mm　·　แสง '+fmt(c.light*100)+'%　·　หน่วง '+Math.round(c.delay*1000)+' ms　·　noise '+fmt(c.noise*1000)+' mm'+eta
}
function status(){
 $('status').textContent=!S.condition?'ครบ 300 การทดลอง':S.paused?'พักแล้ว':'● LIVE　รอบ '+S.condition.round+' / 100'
 $('pause').disabled=!S.condition;$('pause').textContent=S.paused?'ต่อ':'พัก'
}
function stop(){playing=false;$('play').textContent='เล่นย้อนหลัง'}
async function review(j){
 const id=++token;stop()
 const arr=offline?offline.frames[j-1]:await api('round/'+j)
 if(id!==token)return
 saved=arr;rev=j;at=Math.round((H[j-1].condition.event+.25)*20)
 $('seek').disabled=$('play').disabled=false;$('seek').value=at;totals();render()
}
$('grid').onclick=e=>{if(e.target.dataset.j)review(+e.target.dataset.j).catch(fail)}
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
 if(!S.condition)return review(H.findIndex(r=>r.scores.cross.wrong)+1||H.length)
 if(!rev)render()
}
async function draw(images,data){
 await Promise.all(sc.map(async(s,j)=>{
  const bitmap=await createImageBitmap(images[j]),g=sub(s,'.cam canvas').getContext('2d')
  if(!rev){
   g.drawImage(bitmap,0,0);g.strokeStyle=g.fillStyle='#a6d8ff';g.font='bold 23px Consolas';g.lineWidth=4
   for(const [x,y,r,b,p] of data[s].boxes){g.strokeRect(x,y,r-x,b-y);g.fillText('person '+fmt(p/1000),x+4,Math.max(27,y-4))}
  }
  bitmap.close()
 }))
}
async function run(){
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
   if(!S.condition&&!rev)await review(H.length)
   if(S.condition)F=Object.fromEntries(sc.map(s=>[s,[]]))
  }
 }
}
function fail(e){$('status').textContent='หยุด · '+e.message;$('status').style.color=red;console.error(e)}
run().catch(fail)
