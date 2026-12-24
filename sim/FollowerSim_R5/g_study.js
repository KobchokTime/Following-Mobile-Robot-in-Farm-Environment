const $=k=>document.getElementById(k),off=window.RECORD
const arms=['G','confidence_off','terrain_off','memory_off'],labels=['G เต็มระบบ','ปิดความมั่นใจ','ปิดปรับเบรก','ปิดความจำ']
const colors=['#60e6c1','#ffbf71','#b99bff','#71c2ff'],sc=['cross','twin','tree'],names=['เดินตัดหน้า','เสื้อเหมือนกัน','ผ่านหลังต้นไม้']
let S,H,plan,view,live,archive,rev=0,at=0,token=0,playing=false
const sum=(a,fn)=>a.reduce((n,x)=>n+Number(fn(x)),0),med=(a,k)=>{const x=a.map(r=>r[k]).sort((a,b)=>a-b);return x.length?(x[x.length>>1]+x[(x.length-1)>>1])/2:NaN}
const fmt=(x,n=2)=>Number.isFinite(x)?x.toFixed(n):'—'
const row=(i,values)=>'<tr><td style="color:'+colors[i]+'">● '+labels[i]+'</td>'+values.map(v=>'<td>'+v+'</td>').join('')+'</tr>'
async function api(path,body){
 const r=await fetch('/'+path,body===undefined?{}:{method:'POST',headers:{'Content-Type':'application/octet-stream'},body})
 if(!r.ok)throw Error((await r.text()).slice(0,180))
 const z=await r.json();if(z.error)throw Error(z.error);return z
}
$('cards').innerHTML=sc.map((s,i)=>'<article><div class="row"><h2>'+names[i]+'</h2><span class="num" id="time'+s+'"></span></div><canvas width="640" height="400" id="pic'+s+'"></canvas><div class="over"><table><thead><tr><th>รุ่น</th><th>ระยะ m</th><th>ในช่วง %</th><th>LOST s</th><th>'+(i===2?'HOLD ไกล s</th><th>ขอบ cm':'ถูกคน %')+'</th></tr></thead><tbody id="v'+s+'"></tbody></table></div><small id="state'+s+'"></small></article>').join('')
function totals(){
 const n=H.length
 $('n').textContent=n+' / 100'
 let ref=0,main='',tree=''
 arms.forEach((k,i)=>{
  const a=H.map(r=>r[k]),b=a.flatMap(z=>sc.map(s=>z[s])),t=a.map(z=>z.tree)
  const count=(list,x)=>sum(list,z=>z[x]),far=count(t,'far_hold_s')
  if(!i)ref=far
  main+=row(i,[...sc.map(s=>sum(a,z=>z[s].passed)+'/'+n),count(b,'passed')+'/'+b.length,count(b,'switches'),fmt(count(b,'lost_s')),fmt(count(b,'far_hold_s')),count(b,'overlap')])
  tree+=row(i,[fmt(far),i?(far>ref?'+':'')+fmt(far-ref):'—',fmt(count(t,'lost_s')),fmt(med(t,'coverage')),fmt(med(t,'rmse'),3),sum(t,z=>z.final==='T')+'/'+n,count(t,'overlap')])
 })
 $('totals').innerHTML=main;$('trees').innerHTML=tree
 $('grid').innerHTML=plan.map((c,i)=>{
  if(i>=n)return '<button disabled></button>'
  const pass=arms.map(a=>sum(sc,s=>H[i][a][s].passed)),bg=pass.map((p,j)=>(p===3?colors[0]:p===0?'#fc7c89':'#cc914b')+' '+j*25+'% '+(j+1)*25+'%').join(',')
  return '<button data-j="'+(i+1)+'" class="'+(i+1===rev?'active':'')+'" title="#'+(i+1)+' · '+pass.join(' / ')+'" style="background:linear-gradient('+bg+')"></button>'
 }).join('')
 $('shortcuts').innerHTML=[[11,'เบรก'],[16,'เสื้อเหมือน'],[20,'ระยะขอบ G'],[26,'ทางอ้อม'],[52,'หยุดรอนาน'],[57,'ตามเป้า'],[67,'ระยะเฉียด']].filter(([i])=>i<=n).map(([i,t])=>'<button data-j="'+i+'">#'+i+' · '+t+'</button>').join('')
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
 for(let i=0;i<4;i++){
  const p=now[i];g.strokeStyle=colors[i];g.lineWidth=3;g.setLineDash([10-i*2,i*3]);g.beginPath()
  for(let h=0;h<=j;h++){let u=tracks[i][h];g.lineTo(X(u[5]),Y(u[6]))}
  g.stroke();g.setLineDash([]);g.save();g.translate(X(p[5]),Y(p[6]));g.rotate(-p[7])
  if(p[14])g.strokeStyle='#ff5060'
  const a=scale*.25,b=scale*.24
  g.strokeRect(-a,-b,2*a,2*b);g.beginPath();g.moveTo(0,0);g.lineTo(1.4*a,0);g.stroke();g.restore()
  g.fillStyle=colors[i];g.font='bold 18px Consolas';g.fillText(['G','−C','−T','−M'][i],X(p[5])-38+21*i,Y(p[6])+b+23)
 }
}
function render(){
 const c=rev?plan[rev-1]:S.condition;if(!c)return
 const source=rev?archive:live, j=rev?at:source[arms[1]].tree.length-1
 $('detail').textContent=(rev?'ย้อนหลัง':'กำลังรัน')+' #'+c.round+' · seed '+c.seed+' · '+c.pace+' m/s · พื้น '+c.rough+' mm · หน่วง '+Math.round(c.delay*1000)+' ms'
 if(j<0)return
 sc.forEach(s=>{
  const tracks=arms.map(a=>source[a][s])
  if(rev||!+$('view').value)map($('pic'+s).getContext('2d'),tracks,j)
  $('time'+s).textContent=fmt(j/20)+' / 30 s'
  $('v'+s).innerHTML=tracks.map((a,i)=>{
   let far=0,lost=0,band=0,ok=0;const p=a[j]
   for(let h=0;h<=j;h++){const x=a[h];band+=x[1]>=.899999999&&x[1]<=1.500000001;if(h<j){far+=x[2]==='HOLD'&&x[1]>1.500000001;lost+=x[2]==='LOST';ok+=x[3]==='T'}}
   return row(i,[fmt(p[1]),fmt(100*band/(j+1),1),fmt(lost/20),...(s==='tree'?[fmt(far/20)]:[]),s==='tree'?fmt(100*gap(p),1):fmt(100*ok/j,1)])
  }).join('')
  $('state'+s).innerHTML=tracks.map((a,i)=>{const p=a[j];return '<span style="color:'+(p[14]?'#ff7685':colors[i])+'">'+(p[14]?'OVERLAP':p[16]?.toUpperCase()||p[2])+(rev?(H[rev-1][arms[i]][s].passed?' ✓':' ×'):'')+'</span>'}).join(' · ')
 })
}
function status(){
 $('bar').style.width=(H.length+(S.condition?S.index/601:0))+'%'
 $('status').textContent=!S.condition?'ครบ 100 รอบ · 1,200 ผล':S.paused?'พักแล้ว':'● LIVE　'+S.condition.round+' / 100'
 $('pause').disabled=!S.condition;$('pause').textContent=S.paused?'ต่อ':'พัก'
 $('view').disabled=!!rev||!S.condition
}
function stop(){playing=false;$('play').textContent='เล่น'}
async function review(i,second){
 const id=++token;stop()
 const rr=off?off.frames[i-1]:await api('review/'+i)
 if(id!==token)return
 archive=rr;rev=i;at=Math.round(20*(second??(plan[i-1].event+.25)))
 $('view').value='0';$('play').disabled=$('seek').disabled=false;$('seek').value=at;totals();render();status()
}
$('grid').onclick=e=>{if(e.target.dataset.j)review(+e.target.dataset.j).catch(fail)}
$('shortcuts').onclick=e=>{let i=+e.target.dataset.j;if(i)review(i,({11:25,52:25,16:30,20:17.6,26:23.2,43:18.6,57:16,67:30})[i]).catch(fail)}
$('latest').onclick=()=>{if(!S.condition)return review(H.length).catch(fail);token++;rev=0;stop();$('play').disabled=$('seek').disabled=true;status();totals();render()}
$('play').onclick=()=>{if(playing)return stop();if(at>=600)at=0;playing=true;$('play').textContent='หยุด'}
$('seek').oninput=e=>{stop();at=+e.target.value;render()}
$('view').onchange=render
setInterval(()=>{if(playing&&rev){at=Math.min(at+2,600);$('seek').value=at;render();if(at>=600)stop()}},100)
$('pause').onclick=async()=>{try{S.paused=(await api(S.paused?'resume':'pause','')).paused;status()}catch(e){fail(e)}}
async function sync(){
 S=off?{history:off.history,condition:null,index:0}:await api('state')
 H=S.history;status();totals()
 if(!S.condition)return review(20,17.6)
 live=S.series;live.G=await api('base/'+S.condition.round);render()
}
async function run(){
 plan=off?off.plan:await api('plan')
 if(off)$('csv').href='data:text/csv;base64,'+off.csv
 await sync()
 if(!S.condition)return
 view=await import('./camera.js');await view.setup()
 let last=0
 while(S.condition){
  if(S.paused){await new Promise(r=>setTimeout(r,750));await sync();continue}
  const c=S.condition
  if(c.round!==last){view.terrain(c.rough);view.light(c.light);last=c.round;status()}
  const pics=await Promise.all(arms.slice(1).flatMap(a=>sc.map(s=>view.snap(s,S.live[s][a]))))
  const header=new Uint32Array([c.round,S.index,...pics.map(p=>p.size)])
  const z=await api('step',new Blob([header,...pics]))
  if(z.resync){await sync();continue}
  const data=z.tail||z.live
  for(const a of arms.slice(1))for(const s of sc)live[a][s].push(...data[s][a].rows)
  const opt=+$('view').value
  if(!rev&&opt)await Promise.all(sc.map(async(s,i)=>{
    const b=await createImageBitmap(pics[(opt-1)*3+i]),g=$('pic'+s).getContext('2d')
    if(!rev){g.fillStyle='#08121b';g.fillRect(0,0,640,400);g.drawImage(b,53.333,0,533.333,400);g.lineWidth=3;g.strokeStyle=colors[opt]
     for(const [x,y,r,d] of data[s][arms[opt]].boxes)g.strokeRect(53.333+x*5/6,y*5/6,(r-x)*5/6,(d-y)*5/6)}
    b.close()
  }))
  if(!rev)render()
  S=z;if(z.last){H.push(z.last);totals();if(S.condition){live={G:await api('base/'+S.condition.round)};for(const a of arms.slice(1))live[a]={cross:[],tree:[],twin:[]}}
   else if(!rev)await review(20,17.6)}
  status()
 }
}
function fail(e){$('status').textContent='หยุด · '+e.message;$('status').style.color='#ff7685';console.error(e)}
run().catch(fail)
