"""Create a portable read-only copy of the MC results with gap plots for all five trials."""
import json, gzip, math
from pathlib import Path
base=Path(__file__).resolve().parent
d=base/'recovery100'
baseline=json.loads((base/'steer100'/'summary.json').read_bytes())
data=json.loads((d/'summary.json').read_bytes())
assert data
labels=['เดินสลับซ้ายขวา','เดินตรง','หยุดแล้วเดินต่อ','เลี้ยว 53°','กล้องขาด 4 วิ']
names=['slalom','straight','stop','bend','loss']
for i,r in enumerate(data):
    assert r['condition']==baseline[i]['condition']
    r['old']=baseline[i]['scores']
    r['previous']=baseline[i]['passed']
    prior=json.loads(gzip.decompress((base/'steer100'/f'{i+1:03}.json.gz').read_bytes()))['frames']
    for s in names:
        r['old'][s]['peak_deg']=math.degrees(max(abs(o[15]) for o in prior[s]))
        r['old'][s]['off_axis_s']=sum(abs(o[15])>math.radians(35) for o in prior[s][:-1])/20
        r['old'][s]['lost_s']=sum(x[24]=='LOST' for x in prior[s][:-1])*.05
    r['ref']=[[round(o[13]*1000) for o in prior[s]] for s in names]
    f=json.loads(gzip.decompress((d/f'{i+1:03}.json.gz').read_bytes()))['frames']
    r['oldAngle']=[[round(math.degrees(abs(o[15]))*10) for o in prior[s]] for s in names]
    r['newAngle']=[[round(math.degrees(abs(o[15]))*10) for o in f[s]] for s in names]
    r['oldSpeed']=[[round(o[14]*1000) for o in prior[s]] for s in names]
    r['newSpeed']=[[round(o[14]*1000) for o in f[s]] for s in names]
    r['lines']=[[round(o[13]*1000) for o in f[s]] for s in names]
report="""<!doctype html><html lang="th"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>FollowerSim · Recovery + Turn Speed · Monte Carlo</title>
<style>""" + (base/'mc.css').read_text(encoding='utf-8') + """
button.cell{cursor:pointer}#cards .graph{height:145px}code{font-family:Consolas,monospace}
#bars{display:flex;flex-wrap:wrap;gap:10px}#bars section{flex:1;min-width:180px;background:#191d23;padding:15px;border-radius:7px}
#bars p{margin:7px 0 2px;color:#c3ced8;font-size:12px}#bars b{float:right}.bar{background:#343943;height:6px}.bar div{height:100%;background:#76c9ef}
#grid .cell.selected{outline:2px solid white;z-index:1}article h2{text-align:center;font-size:14px;padding:10px}article .result{text-align:center;font-size:17px}#condition{color:#b4c1ce}#legend{margin-bottom:14px}
.old{color:#ffbf79}.new{color:#72ceff}#grid .both{background:#719bc8}#grid .neither{background:#826e79}
.info{display:block}.info div{display:flex;align-items:center;justify-content:space-between;margin-bottom:4px}.info b{font-size:clamp(11px,1.12vw,16px)}.bar{margin:3px 0}.result{font-weight:600}#bars section{min-width:165px}#cards article .result{font-size:14px}.matrix{padding-bottom:2px}
@media(min-width:760px) and (max-width:970px){#cards{grid-template-columns:repeat(5,minmax(0,1fr))}.info{padding:4px;font-size:10px}.info b{font-size:10px}}
</style>
<header><b>Follower<span>Sim</span></b><strong>Steering → Recovery + Turn Speed · YOLOv8n + LiDAR</strong><i></i><span id="total"></span></header>
<main>
<div class="strip"><h2>ผลสะสม</h2><i></i><span id="rate"></span></div>
<section class="matrix"><div class="strip"><span class="good">■ พลิกเป็นผ่าน</span><span style="color:#719bc8">■ ผ่านทั้งคู่</span><span style="color:#a08e97">■ ไม่ผ่านทั้งคู่</span><span class="bad">■ กลับมาไม่ผ่าน</span><i></i><span>เลือกคอลัมน์เพื่อดูผลทั้ง 5 ฉากของรอบนั้น</span></div><div id="grid"></div><br></section>
<div class="strip"><button id="prev">‹</button><h1 id="round"></h1><button id="next">›</button><i></i><span id="condition"></span></div>
<div class="strip"><b class="old">┄ Steering</b><b class="new">━ Recovery + Turn Speed</b><button id="toggle">ดูกราฟความเร็ว</button><button id="r64">รอบ 64</button><button id="r75">รอบ 75</button><button id="r98">รอบ 98</button><i></i><span id="diff"></span></div><div id="cards"></div><footer id="legend">กราฟระยะตาม 0–30 วินาที · เส้นประสีเขียว = 1.20 m · ช่วงสีเขียว = 0.90–1.50 m · ต้องอยู่ในช่วง ≥ 85% และ RMSE ≤ 0.26 m · ต้องมีผล fusion และไม่มีการชนคน</footer>
<p id="tracking"></p><h2>อัตราผ่านรายฉาก แยกตามสภาพจำลอง</h2><p><small>แต่ละรอบใช้เงื่อนไขเดียวกัน 5 ฉาก ปัจจัยหลายอย่างเปลี่ยนพร้อมกัน ผลนี้แสดงความสัมพันธ์ในซิมเท่านั้น</small></p>
<div id="bars"></div>
<footer>ทั้งสองชุดใช้ Steering เดิม · รุ่นใหม่ยืนยันเป้าหมายหลังหมดเวลาด้วยภาพสองเฟรมและสแกนต่อเนื่อง พร้อมปรับความเร็วตามระยะและทิศการหมุน · จูนด้วยบางกรณีในชุดนี้ ผลเป็นการทดสอบซ้ำด้วย seed เดิม · MuJoCo · 30 s × 601 จุดต่อฉาก · กล้องจำลอง 5 Hz · LiDAR จำลอง 10 Hz · YOLO conf ที่ใช้จริง 0.25 (โปรไฟล์ 0.45) · seed 20261217</footer></main>
<script>
const data=__DATA__,names=__NAMES__,labels=__LABELS__,n=data.length,$=s=>document.getElementById(s),pc=(a,b)=>b?(100*a/b).toFixed(1)+'%':'—',fix=(a,b=3)=>a.toFixed(b)
let mode=0,index=0,pass=data.reduce((v,r)=>v+r.passed,0),all=data.filter(r=>r.passed===5).length
$('total').textContent=n+' รอบ · '+(n*5)+' การทดลอง'
const before=data.reduce((sum,x)=>sum+x.previous,0),wins=data.flatMap(x=>names.map(s=>Number(x.scores[s].passed)-Number(x.old[s].passed)))
$('diff').textContent='พลิกเป็นผ่าน '+wins.filter(x=>x>0).length+' คู่ · กลับมาไม่ผ่าน '+wins.filter(x=>x<0).length+' คู่'
$('rate').textContent='ผ่านรายฉาก '+before+' → '+pass+' / '+n*5+' ('+pc(before,n*5)+' → '+pc(pass,n*5)+')　·　ผ่านครบชุด '+data.filter(x=>x.previous===5).length+' → '+all+' / '+n+' รอบ'
const summarize=k=>data.flatMap(x=>Object.values(x[k])).filter(x=>x.lost_s>0).length
$('tracking').textContent='จำนวนการทดลองที่เกิด LOST อย่างน้อยหนึ่งครั้ง  '+summarize('old')+' → '+summarize('scores')+' จาก '+n*5+' การทดลอง'
let grid='<small>ฉาก / รอบ</small>'
for(let k=0;k<10;k++)grid+='<small style="grid-column:span 10">'+(k*10+1)+'–'+(k*10+10)+'</small>'
names.forEach((s,j)=>{
 grid+='<div>'+labels[j]+'</div>'
 for(let k=0;k<100;k++){
  const z=data[k]?.scores[s]
  grid+='<button class="cell '+(z?(z.passed?(data[k].old[s].passed?'both':'yes'):(data[k].old[s].passed?'no':'neither')):'')+'" data-i="'+k+'" '+(z?'':'disabled')+' title="'+labels[j]+' · รอบ '+(k+1)+'"></button>'
 }
})
$('grid').innerHTML=grid
const gapNote=$('legend').textContent
function show(i){
 index=(i+n)%n
 document.querySelectorAll('.cell').forEach(c=>c.classList.toggle('selected',+c.dataset.i===index))
 const r=data[index],p=r.condition
 $('round').textContent='รอบ '+(index+1)+' · ผ่าน '+r.previous+' → '+r.passed+'/5'
 $('condition').textContent='เดิน '+p.pace+' m/s　พื้น '+p.rough+' mm　แสง '+fix(100*p.light,1)+'%　หน่วง '+p.delay*1000+' ms　Noise '+fix(p.noise*1000,2)+' mm'
 const speed=mode===1,angle=mode===2
 const ref=speed?r.oldSpeed:angle?r.oldAngle:r.ref,lines=speed?r.newSpeed:angle?r.newAngle:r.lines
 $('legend').textContent=speed?'ความเร็วเดินหน้าของหุ่น 0–30 วินาที · เส้นประสีเขียวที่ 0 m/s · ค่าติดลบคือถอยหลัง':angle?'กราฟขนาดมุมระหว่างหัวหุ่นกับเป้าหมาย 0–30 วินาที · เส้นประ 35° เป็นจุดอ้างอิงของการติดตาม · เกณฑ์ผ่านวัดจากระยะ การชน และ fusion':gapNote
 $('toggle').textContent=['ดูกราฟความเร็ว','ดูกราฟมุม','ดูกราฟระยะ'][mode]
 const low=speed?Math.min(-50,...[...ref,...lines].map(a=>Math.min(...a)-30)):0
 const high=Math.max(speed?950:angle?450:2100,...[...ref,...lines].map(a=>Math.max(...a)+100))
 $('cards').innerHTML=names.map((s,j)=>{
  const z=r.scores[s],a=lines[j],k=data.filter(o=>o.scores[s].passed).length,y=t=>146-(t-low)*140/(high-low)
  const o=r.old[s],before=data.filter(v=>v.old[s].passed).length
  const fmt=z=>z.passed?'ผ่าน':'ไม่ผ่าน'
  const info=(label,x,y)=>'<div>'+label+'<b><span class="old">'+x+'</span> → <span class="new">'+y+'</span></b></div>'
  const oldpts=ref[j].map((v,l)=>(l/2)+','+y(v).toFixed(1)).join(' ')
  const pts=a.map((v,l)=>(l/2)+','+y(v).toFixed(1)).join(' ')
  return '<article><h2>'+labels[j]+'</h2><div class="result '+(z.passed?'good':'bad')+'">'+fmt(o)+' → '+fmt(z)+'</div><svg viewBox="0 0 300 160" width="100%"><rect x="0" width="300" y="'+y(speed?0:angle?350:1500)+'" height="'+(y(speed?0:angle?0:900)-y(speed?0:angle?350:1500))+'" fill="#aff07625"/><path d="M0 '+y(speed?0:angle?350:1200)+'h300" stroke="#aff076" stroke-dasharray="5 4"/><polyline fill="none" stroke="#ffbf79" stroke-dasharray="5 3" stroke-width="2" points="'+oldpts+'"/><polyline fill="none" stroke="#72ceff" stroke-width="2" points="'+pts+'"/><text fill="#aaa" font-size="12" x="6" y="14">'+(speed?fix(high/1000,2)+' m/s':angle?fix(high/10,0)+'°':fix(high/1000,1)+' m')+'</text></svg><div class="info">'+info('มุมสูงสุด °',fix(o.peak_deg,1),fix(z.peak_deg,1))+info('เกิน 35° (s)',fix(o.off_axis_s,2),fix(z.off_axis_s,2))+info('RMSE (m)',fix(o.rmse),fix(z.rmse))+info('ในเป้า %',fix(o.coverage,1),fix(z.coverage,1))+info('ยืนยันซ้ำ','—',z.tracking.confirmed_after_timeout||0)+info('YOLO /151',o.hits,z.hits)+info('LOST (s)',fix(o.lost_s,2),fix(z.lost_s,2))+'</div><div class="summary">ผ่านสะสม '+before+' → '+k+'/'+n+'</div></article>'
 }).join('')
}
$('grid').onclick=e=>{if(e.target.dataset.i)show(+e.target.dataset.i)}
$('prev').onclick=()=>show(index-1);$('next').onclick=()=>show(index+1);
$('toggle').onclick=()=>{mode=(mode+1)%3;show(index)}
for(const num of [64,75,98]){
 $('r'+num).disabled=n<num
 $('r'+num).onclick=()=>show(num-1)
}
show(n>=64?63:0)
for(let [key,title,cuts,factor] of [['pace','ความเร็วคน (m/s)',[.5,.6],1],['rough','ความขรุขระ (mm)',[22,32],1],['light','แสง (%)',[90,110],100],['noise','Noise (mm)',[12,19],1000],['delay','ความหน่วง (ms)',[150,200,250,300],1000]]){
 const bounds=[0,...cuts,Infinity]
 let html='<section>'+title
 for(let i=0;i<bounds.length-1;i++){
  const a=bounds[i],b=bounds[i+1],set=data.filter(r=>r.condition[key]*factor>=a&&r.condition[key]*factor<b),k=set.reduce((x,r)=>x+r.passed,0),m=set.length*5
  const label=key==='delay'?100+i*50:!a?'&lt; '+b:b===Infinity?'≥ '+a:a+'–&lt;'+b
  const old=set.reduce((x,r)=>x+r.previous,0)
  html+='<p>'+label+'<b>'+old+' → '+k+' / '+m+'</b></p><div class="bar"><div style="background:#ffbf79;width:'+(m?100*old/m:0)+'%"></div></div><div class="bar"><div style="width:'+(m?100*k/m:0)+'%"></div></div>'
 }
 $('bars').innerHTML+=html+'</section>'
}
</script></html>"""
report=report.replace('__DATA__',json.dumps(data,separators=(',',':'))).replace('__NAMES__',json.dumps(names)).replace('__LABELS__',json.dumps(labels))
(d/'review.html').write_text(report,encoding='utf-8')
print('review.html',len(data),'rounds')
