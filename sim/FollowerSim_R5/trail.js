const $=id=>document.getElementById(id),names={cross:'คนเดินตัดหน้า',twin:'เสื้อเหมือนกัน',tree:'เป้าหมายผ่านหลังต้นไม้'},sc=Object.keys(names)
const mint='#69e2bf',red='#ff7685',amber='#ecbc6a',color={T:mint,D:red,O:amber,'?':amber,'-':'#62778b'},fmt=x=>x.toFixed(2)
const offline=window.RECORD
let prior,middle,midFrames,plan,P,F,G,S,rev=0,saved,at=0,playing=false,t0,base,token=0,last=0,view
async function api(path,body){
 const r=await fetch('/'+path,body===undefined?{}:{method:'POST',headers:{'Content-Type':'application/octet-stream'},body})
 if(!r.ok)throw Error((await r.text()).slice(0,160))
 const d=await r.json();if(d.error)throw Error(d.error);return d
}
$('cards').innerHTML=sc.map((s,i)=>'<article id="'+s+'"><div class="row"><h2><i>0'+(i+1)+'</i>'+names[s]+'</h2><span class="state"></span></div><div class="cam"><canvas width="640" height="480"></canvas><b></b></div><canvas class="radar" width="640" height="214"></canvas><div class="trackline" style="color:#f3bb71">H+P <canvas class="strip b" width="601" height="16"></canvas></div><div class="trackline" style="color:#87bcff">N <canvas class="strip mid" width="601" height="16"></canvas></div><div class="trackline good">O <canvas class="strip c" width="601" height="16"></canvas></div><div class="values"></div><div class="row sum"></div></article>').join('')
const sub=(s,k)=>$(s).querySelector(k)
const sum=(a,f)=>a.reduce((n,z)=>n+Number(f(z)),0)

function totals(){
 const n=P.length,b=prior.slice(0,n).flatMap(r=>Object.values(r)),c=P.flatMap(r=>Object.values(r))
 const both=(k,num=x=>x)=>[b,middle.slice(0,n).flatMap(r=>Object.values(r)),c].map(a=>num(sum(a,z=>z[k]))).join(' → ')
 $('stats').innerHTML=[['รอบเสร็จแล้ว',n+' / 100'],['ผ่านจาก '+n*3+' ครั้ง',both(0)],['ID switches',both(1)],['เวลาตามผิดคน (s)',both(4,fmt)],['เวลา LOST (s)',both(3,fmt)]].map(([k,v])=>'<div><label>'+k+'</label><b>'+v+'</b></div>').join('')
 const metric=(key,fn)=>[prior.slice(0,n),middle.slice(0,n),P].map(items=>n?fn(items.map(z=>+z.tree[key])):'—').join(' → ')
 const median=a=>{a.sort((x,y)=>x-y);return (a[(a.length-1)>>1]+a[a.length>>1])/2}
 const total=a=>sum(a,x=>x)
 $('treeStats').innerHTML='<b>ฉากต้นไม้ · H+P → N → O</b>'+[['ผ่านลำต้น',11,total],['หยุดค้าง',12,total],['HOLD ไกล (s)',8,a=>fmt(total(a))],['LOST (s)',3,a=>fmt(total(a))],['ในระยะ มัธยฐาน (%)',9,a=>fmt(median(a))],['RMSE มัธยฐาน (m)',6,a=>median(a).toFixed(3)],['กรอบซ้อน (รอบ)',10,total],['สลับคน (ครั้ง)',1,total]].map(([k,key,fn])=>'<span>'+k+' <b>'+metric(key,fn)+'</b></span>').join('')
 let grid='<small>รอบ</small>'+Array.from({length:10},(_,i)=>'<small style="grid-column:span 10">'+(i*10+1)+'–'+(i*10+10)+'</small>').join('')
 for(const s of sc){
  const pair=k=>[prior.slice(0,n),middle.slice(0,n),P].map(a=>sum(a,z=>z[s][k])).join(' → ')
  sub(s,'.sum').innerHTML='<b>ผ่าน '+pair(0)+' / '+n+'</b><span>สลับ '+pair(1)+' ครั้ง</span>'
  const paired=fn=>[prior.slice(0,n),middle.slice(0,n),P].map(arr=>sum(arr,row=>fn(row[s][5]))).join(' → ')
  const identity=paired(reasons=>!reasons.some(k=>['end_id','wrong_id','id_coverage'].includes(k)))
  const end=paired(reasons=>!reasons.includes('end_id'))
  sub(s,'.sum').innerHTML+='<small style="width:100%">ผ่านเกณฑ์ตัวตน '+identity+'　·　จบที่คนเดิม '+end+'</small>'
  grid+='<small>'+({cross:'เดินตัดหน้า',twin:'เสื้อเหมือน',tree:'หลังต้นไม้'})[s]+'</small>'
  for(let j=1;j<=100;j++){
   const z=P[j-1]?.[s],o=prior[j-1][s],m=middle[j-1][s]
   grid+='<button data-j="'+j+'" class="'+(j===rev?'current':'')+'" '+(z?'style="background:'+(z[0]?(o[0]&&m[0]?'#7ab6ff':mint):(o[0]||m[0])?red:amber)+'" title="'+names[s]+' #'+j+' · '+[o,m,z].map((v,i)=>'PNO'[i]+' '+(v[0]?'PASS':v[5].join(' / '))).join(' → ')+'"':'disabled')+'></button>'
  }
 }
 $('grid').innerHTML=grid
}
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
 shape(h.alt,cyan,[7,5]);shape(h.path,lime,[])
 if(h.crumb)mark(g,project(...h.crumb),'#ffad62',10,true)
 if(h.curve)shape(h.curve,'#ffcf6b',[6,3])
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
 const g=sub(s,'.radar').getContext('2d')
 g.fillStyle='#07131c';g.fillRect(0,0,640,214)
 if(!h)return
 const N=(x,y)=>[60+x*84,107-y*84]
 g.save();g.beginPath();g.rect(0,0,345,214);g.clip()
 gridCells(h,(x,y,v)=>{const [a,b]=N(x,y);g.fillStyle=v===2?'#ff6774':'#193e47';g.fillRect(a-4,b-4,8,8)})
 for(let x=0;x<=3;x++)stroke(g,[N(x,-2),N(x,2)],'#37505c',1,[3,5])
 stroke(g,[N(-.6,0),N(3.4,0)],'#49616c',1)
 g.fillStyle='#4b8dad';g.fillRect(39,87,42,40)
 drawPlan(g,h,N,84)
 g.restore()
 g.font='bold 23px Consolas';g.fillStyle=h.mode==='REPLAN'?amber:mint;g.fillText($('layer').value+' / '+h.mode,360,38)
 g.fillStyle=['blocked','confirm'].includes(h.gate)?red:'#b2cadb';g.fillText(({blocked:'NO VALID ARC',confirm:'BRAKE CHECK',go:'ARC OK',release:'RELEASE'})[h.gate]||(!h.cmd?'NO NEW CMD':'DIRECT'),360,76)
 g.font='21px Consolas';g.fillStyle='white';g.fillText('v   '+(h.cmd?fmt(h.cmd[0])+' m/s':'—'),360,116)
 g.fillText('ω   '+(h.cmd?fmt(h.cmd[1])+' rad/s':'—'),360,151)
 g.font='18px Consolas';g.fillStyle='#9ab5c4';g.fillText(h.crumb?'BREADCRUMB   '+fmt(h.crumb[0])+' m':h.gap_set?'GAP SET  '+fmt(h.gap_set)+' m':h.radius?'PLAN R  '+fmt(h.radius)+' m':'GRID  0.10 m  /  5 Hz',360,192)
}
function cameraPlan(g,h){
 if(!h)return
 // Pinhole projection in the body frame on locally level ground.
 const N=(x,y,z=0)=>x>.32?[320-457*y/(x-.204),240+457*(.855-z)/(x-.204)]:null
 drawPlan(g,h,N,1)
 gridCells(h,(x,y,v)=>{if(v==2)mark(g,N(x,y,.715),'#ff5268',4)})
 if(h.goal)mark(g,N(...h.goal,.90),violet,13,true)
 if(h.obstacle)mark(g,N(...h.obstacle,.715),amber,22,true)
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
 const layer=$('layer').value==='P'?bs:$('layer').value==='N'?ms:fs, stamp=layer[(layer.length-1)&~3]
 if($('adas').checked&&stamp[17]){
  let c=Math.cos(stamp[7]),s=Math.sin(stamp[7])
  drawPlan(g,stamp[17],(x,y)=>[X(stamp[5]+x*c-y*s),Y(stamp[6]+x*s+y*c)],scale)
 }
 function chassis(p,col,tag,offset){
  g.save();g.translate(X(p[5]),Y(p[6]));g.rotate(-p[7])
  g.fillStyle=col+'44';g.strokeStyle=p[14]?red:col;g.lineWidth=3
  g.fillRect(-scale*.25,-scale*.24,scale*.5,scale*.48)
  g.strokeRect(-scale*.25,-scale*.24,scale*.5,scale*.48)
  g.beginPath();g.moveTo(0,0);g.lineTo(scale*.35,0);g.stroke();g.restore()
  g.fillStyle=col;g.font='bold 20px Consolas';g.fillText(tag,X(p[5])+offset,Y(p[6])+scale*.36+20)
 }
 chassis(b,'#f3bb71','P',-26);chassis(m,'#87bcff','N',-5);chassis(f,mint,'O',16)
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
 return [(arm==='b'?'H+P':arm==='mid'?'N':'O')+' · '+(({D:'OTHER',T:'T',O:'OBJ'})[f[3]] || f[3]),fmt(f[1])+' m',a.length>1?(ok*100/(a.length-1)).toFixed(1)+'%':'—',sw,fmt(bad/20)+' s',fmt(lost/20)+' s']
}
function treeGap(lines){
 const g=$('gapChart').getContext('2d'),palette=['#f3bb71','#87bcff',mint]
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
  budget.push('<b style="color:'+palette[i]+'">'+['H+P','N','O'][i]+'　'+outside+' / 90</b>'+(outside>90?' เกินเกณฑ์':''))
 })
 $('budget').innerHTML=budget.join('　　 ')
}
function render(){
 const c=rev?plan[rev-1]:S.condition
 if(!c)return
 $('bar').style.width=(P.length+(S.condition?S.index/601:0))+'%'
 for(const s of sc){
  const a=rev?saved[2][s].slice(0,at+1):F[s],f=a.at(-1)
  if(!f)continue
  const b=(rev?saved[0]:G)[s].slice(0,a.length)
  const m=(rev?saved[1]:midFrames)[s].slice(0,a.length)
  if(rev)map(sub(s,'.cam canvas').getContext('2d'),f,a,b,m)
  sub(s,'.radar').style.display=$('adas').checked?'block':'none'
  if($('adas').checked)radar(s,($('layer').value==='P'?b:$('layer').value==='N'?m:a)[(a.length-1)&~3]?.[17])
  const u=sub(s,'.state')
  u.textContent=(f[3]==='D'?'O ตามผิดคน':f[14]?'OVERLAP O':m.at(-1)[14]?'OVERLAP N':b.at(-1)[14]?'OVERLAP P':f[15]==='search'?'SEARCH':f[2])+' / '+({T:'TARGET',D:'OTHER',O:'TREE','?':'UNCLEAR','-':'—'})[f[3]];u.style.color=(f[14]||m.at(-1)[14]||b.at(-1)[14])?red:color[f[3]]
  sub(s,'.cam b').textContent=(rev?'REPLAY':'O RGB')+'  #'+c.round+'   '+fmt(f[0])+' s'+(f[4]?'  BLOCKED':'')
  let left=trace(s,'b',b),mid=trace(s,'mid',m),right=trace(s,'c',a)
  let labels=['รุ่น · ID','ระยะเป้า','ถูกคน','สลับคน','ผิดคน','LOST','โหมด']
  const mode=x=>({camera_timeout:'NO RGB',scan_only:'LiDAR',joint:'RGB+LiDAR',covered:'BLOCKED',partial:'PARTIAL',search:'SEARCH',coast:'COAST',wait:'WAIT'})[x]||'—'
  const label=p=>p[16]?p[16].toUpperCase():mode(p[15])
  const midHud=m[(a.length-1)&~3]?.[17],oHud=a[(a.length-1)&~3]?.[17]
  left.push(label(b.at(-1)))
  mid.push(['PRE-GAP','PREVIEW'].includes(midHud?.mode)?midHud.mode:label(m.at(-1)))
  right.push(label(f))
  labels.push('จุดตาม O');left.push('—');mid.push('—');right.push(oHud?.crumb?fmt(Math.hypot(...oHud.crumb))+' m':'—')
  const coverage=frames=>(100*sum(frames,p=>p[1]>=.899999999&&p[1]<=1.500000001)/frames.length).toFixed(2)+'%'
  labels.push('ในระยะ ≥85%');left.push(coverage(b));mid.push(coverage(m));right.push(coverage(a))
  const farHold=x=>fmt(sum(x.slice(0,-1),p=>p[2]==='HOLD'&&p[1]>1.500000001)/20)+' s'
  labels.push('HOLD ไกล');left.push(farHold(b));mid.push(farHold(m));right.push(farHold(a))
  if(s==='tree'){
   treeGap([b,m,a])
   const dist=p=>{const [x,y,r]=p[12],u=x-p[5],v=y-p[6],ca=Math.cos(p[7]),sa=Math.sin(p[7]);return (100*(Math.hypot(Math.max(0,Math.abs(u*ca+v*sa)-.25),Math.max(0,Math.abs(v*ca-u*sa)-.24))-r)).toFixed(1)+' cm'}
   labels.push('ขอบถึงต้นไม้');left.push(dist(b.at(-1)));mid.push(dist(m.at(-1)));right.push(dist(f))
  }
  if(rev){
   labels.push('RMSE ทั้งรอบ','ผลรอบนี้')
   for(const [side,z] of [[left,prior[rev-1][s]],[mid,middle[rev-1][s]],[right,P[rev-1][s]]])side.push(z[6].toFixed(3)+' m',z[0]?'ผ่าน':z[5].includes('wrong_id')?'ผิดคน':'ไม่ผ่าน')
  }
  sub(s,'.values').innerHTML=labels.map((k,i)=>'<div>'+k+'<b>'+left[i]+'</b><b>'+mid[i]+'</b><b>'+right[i]+'</b></div>').join('')
 }
 const n=P.length+(S.condition?S.index/601:0)
 const eta=n>base+.2&&S.condition&&!S.paused?'　·　เหลือประมาณ '+Math.ceil((performance.now()-t0)/60000*(100-n)/(n-base))+' นาที':''
 $('detail').textContent=(rev?'ย้อนหลัง':'กำลังทดสอบ')+' รอบ '+c.round+'　·　seed '+c.seed+'　·　เดิน '+c.pace+' m/s　·　พื้น '+c.rough+' mm　·　แสง '+fmt(c.light*100)+'%　·　หน่วง '+Math.round(c.delay*1000)+' ms　·　noise '+fmt(c.noise*1000)+' mm'+eta
}
function status(){
 if(!S.condition&&P.length===100){
  $('highlights').hidden=false;$('highlights').style.display='flex'
  const end=a=>sum(a,v=>!v.tree[5].includes('end_id'))
  const overlap=a=>sum(a,v=>v.tree[5].includes('overlap'))
  $('outcome').textContent='ฉากต้นไม้ · จบที่คนเดิม '+end(prior)+' → '+end(middle)+' → '+end(P)+' รอบ จาก 100 รอบ　·　กรอบซ้อน '+overlap(prior)+' → '+overlap(middle)+' → '+overlap(P)+' รอบ'
 }
 $('status').textContent=!S.condition?'ครบ 100 seed · 900 ผล':S.paused?'พักแล้ว':'● LIVE　รอบ '+S.condition.round+' / 100'
 $('pause').disabled=!S.condition;$('pause').textContent=S.paused?'ต่อ':'พัก'
}
$('adas').onchange=$('layer').onchange=()=>{if(rev)render()}
function stop(){playing=false;$('play').textContent='เล่นย้อนหลัง'}
async function review(j,second){
 const id=++token;stop()
 const arr=offline?offline.frames[j-1]:await Promise.all([api('p/'+j),api('n/'+j),api('o/'+j)])
 if(id!==token)return
 saved=arr;rev=j;at=Math.round((second??(j===34?12:plan[j-1].event+.25))*20)
 $('seek').disabled=$('play').disabled=false;$('seek').value=at;totals();render()
}
$('grid').onclick=e=>{if(e.target.dataset.j)review(+e.target.dataset.j).catch(fail)}
for(const [k,i,t] of [['stall',1,9.4],['edge',16,24],['trunk',20,19.8],['switch34',34,12.3],['zero',52,25],['recovered',57,16],['gain',82,22],['hold',67,30],['overlap',74,23]])$(k).onclick=()=>review(i,t).catch(fail)
$('seek').oninput=e=>{stop();at=+e.target.value;render()}
$('play').onclick=()=>{
 if(playing)return stop()
 playing=true;$('play').textContent='หยุดภาพ'
 if(at>=600)at=0
}
setInterval(()=>{if(playing&&rev){at=Math.min(600,at+2);$('seek').value=at;render();if(at===600)stop()}},100)
$('latest').onclick=()=>{
 if(!S.condition)return review(P.length).catch(fail)
 token++;stop();rev=0;$('seek').disabled=$('play').disabled=true;totals();render()
}
$('pause').onclick=async()=>{try{S.paused=(await api(S.paused?'resume':'pause','')).paused;status()}catch(e){fail(e)}}
function highlight(){
 const n=Number((window.location?.hash||'').slice(1))
 return Number.isInteger(n)&&n>=1&&n<=100?review(n,n===34?12.3:n===74?23:17):review(57,16)
}
window.addEventListener?.('hashchange',()=>{if(!S?.condition&&P?.length===100)highlight().catch(fail)})
async function sync(){
 S=offline?{history:offline.history,condition:null,index:0}:await api('state')
 P=S.history;F=S.series;base=P.length+S.index/601;t0=performance.now();last=0
 totals();status()
 if(!S.condition)return highlight()
 ;[G,midFrames]=await Promise.all([api('p/'+S.condition.round),api('n/'+S.condition.round)]);if(!rev)render()
}
async function draw(images,data){
 await Promise.all(sc.map(async(s,j)=>{
  const bitmap=await createImageBitmap(images[j]),g=sub(s,'.cam canvas').getContext('2d')
  if(!rev){
   g.drawImage(bitmap,0,0);g.strokeStyle=g.fillStyle='#a6d8ff';g.font='bold 23px Consolas';g.lineWidth=4
   for(const [i,[x,y,r,b,p]] of data[s].boxes.entries()){g.strokeRect(x,y,r-x,b-y);g.fillText('#'+(data[s].ids[i]||'?')+' '+fmt(p/1000),x+4,Math.max(27,y-4))}
  }
  if(!rev&&$('adas').checked)cameraPlan(g,data[s].rows[0][17])
  bitmap.close()
 }))
}
async function run(){
 const baseline=offline||await api('base'); prior=baseline.P;middle=baseline.N;plan=baseline.plan
 if(offline)$('csv').href='data:text/csv;base64,'+offline.csv
 await sync()
 if(!S.condition)return
 $('status').textContent='โหลดกล้อง 3D'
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
 while(S.condition){
  if(S.paused){if(lock&&!lock.released)await lock.release();await new Promise(r=>setTimeout(r,900));await sync();continue}
  const c=S.condition
  if(c.round!==last){await keepDisplay();view.terrain(c.rough);view.light(c.light);last=c.round;status()}
  const pics=await Promise.all(sc.map(s=>view.snap(s,S.live[s])))
  const header=new Uint32Array([c.round,S.index,...pics.map(p=>p.size)])
  const z=await api('step',new Blob([header,...pics]))
  if(z.resync){await sync();continue}
  const data=z.tail||z.live
  for(const s of sc)F[s].push(...data[s].rows)
  if(!rev){await draw(pics,data);render()}
  S=z
  if(z.last){
   P.push(z.last);totals();status();$('bar').style.width=P.length+'%'
   if(!S.condition&&!rev)await highlight()
   if(S.condition){F=Object.fromEntries(sc.map(s=>[s,[]]));[G,midFrames]=await Promise.all([api('p/'+S.condition.round),api('n/'+S.condition.round)])}
  }
 }
 }finally{document.removeEventListener('visibilitychange',keepDisplay);if(lock&&!lock.released)await lock.release()}
}
function fail(e){
 $('status').textContent='หยุด · '+e.message;$('status').style.color=red;console.error(e)
 if(!offline && /^Camera mismatch #/.test(e.message) && S?.condition){
  const key='trail-retry-'+S.condition.seed
  if(sessionStorage.getItem(key))return
  sessionStorage.setItem(key,'1')
  setTimeout(()=>location.reload(),1200)
 }
}
run().catch(fail)






