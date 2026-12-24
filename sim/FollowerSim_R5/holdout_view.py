"""Self-contained, read-only A/B review. Plot all 601 samples from each archive."""
import base64,math,json,sys
from holdout import unpack,m,OUT,HERE,read,summary_path,manifest
from physics import np

def pack(fs):
    points=np.array([[v[13],v[14],abs(v[15])] for v in fs])
    scaled=np.rint(points*[1000,1000,1800/math.pi])
    assert scaled.shape==(601,3) and np.abs(scaled).max()<32768
    return base64.b64encode(scaled.astype('<i2').tobytes()).decode()

def build(n):
    assert manifest()==read(OUT/'manifest.json')
    items=[]
    plots=[]
    for i in range(1,n+1):
        row=read(summary_path(i))
        packed=OUT/'checks'/f'plot{i:04d}.json'
        if packed.exists():
            plot=read(packed)
            assert plot['sha256']==row['sha256']
        else:
            check,data=unpack(i)
            assert check==row
            plot={'sha256':row['sha256'],'A':{},'B':{}}
            for s in m.ORDER:
                x=pack(data['A'][s]['frames'])
                y=pack(data['B'][s]['frames'])
                plot['A'][s]=x
                plot['B'][s]=None if x==y else y
            m.atomic(packed,m.encode(plot))
        plots.append(plot)
        items.append(dict(condition=row['condition'],scores={k:{s:{f:z[f] for f in ('passed','rmse','coverage','lost_s','fused','hits')} for s,z in row[k]['scores'].items()} for k in 'AB'}))
    if n!=1000:return
    report=read(OUT/'audit.json')
    assert report['rounds']==n
    page=(HERE/'ablation.html').read_text(encoding='utf-8').split('async function poll(){')[0]
    page=page.replace('Ablation A–D','Holdout · A/B').replace('4 รุ่น','2 รุ่น').replace('สี่รุ่น','สองรุ่น').replace('repeat(4,minmax','repeat(2,minmax').replace('max="100"','max="1000"').replace(' / 100 รอบ',' / 1,000 รอบ').replace(' / 500 ชุด',' / 5,000 ชุด').replace('toFixed(1)+\'%\'','toFixed(2)+\'%\'')
    page=page.replace("keys=['A','B','C','D']","keys=['A','B']").replace('[3,1,2,0]','[1,0]').replace('เส้นประ A และ C · เส้นทึบ B และ D','เส้นประสีส้ม A · เส้นทึบสีฟ้า B')
    page=page[:page.index('A และ D มาจากรอบเดิม')]+"""ทดสอบบนซิมด้วย 1,000 seed ใหม่ · ภาพเดียวกันใช้ผล YOLO ร่วมกัน · 601 จุดวัดต่อฉาก · เก็บผลเมื่อไม่เคยล็อกเป้าเป็นไม่ผ่าน · รอบ 616 รันซ้ำด้วย seed เดิมหลังแก้ตัวตรวจข้อมูล"""+page[page.index('</footer>'):]
    page=page.replace(' let grid=',"""}
function matrix(n){
 const offset=100*Math.floor((n-1)/100)
 let grid=""").replace('(i*10+1)','(offset+i*10+1)').replace('(i*10+10)','(offset+i*10+10)').replace('let i=0;i<100;i++','let i=offset;i<offset+100;i++')
    page=page.replace("const g=offline?offline.plots[n-1]:await json('/plot/'+n)", """matrix(n)
 $('jump').value=n
 const packed=offline.plots[n-1],g={A:{},B:{}}
 for(const k of keys)for(const s of scenes){
  const bytes=Uint8Array.from(atob(packed[k][s]||packed.A[s]),c=>c.charCodeAt(0))
  const v=new Int16Array(bytes.buffer)
  g[k][s]=Array.from({length:601},(_,j)=>[v[j*3],v[j*3+1],v[j*3+2]])
 }""").replace("+' mm'\n document.query", "+' mm　·　seed '+p.seed\n document.query")
    page=page.replace("if(!z.passed)bad.push(k+' '+labels[j])","if(!z.passed)bad.push(k+' '+labels[j]+(!z.fused?' (ไม่มี fusion)':''))")
    page=page.replace('<button id="prev">','<input type="number" id="jump" min="1" max="1000" aria-label="ไปที่รอบ" style="width:72px;padding:6px"><button id="prev">')
    links=''.join(f'<button onclick="show({i})">{i}</button>' for i in sorted(set(x[0] for x in report['changes'])))
    page=page.replace('<div id="grid"></div>','<div id="grid"></div><div class="row" style="margin:12px 0"><small>รอบที่ผลผ่านต่างกัน</small>'+links+'<button onclick="show(616)">616 · ไม่มี fusion</button></div>')
    page=page.replace('const offline=null','const offline='+m.encode(dict(items=items,plots=plots)).decode())
    page+="""$('status').textContent='ครบ 10,000 การทดลอง'
$('jump').onchange=e=>{const v=Number(e.target.value);if(Number.isInteger(v)&&v>=1&&v<=1000)show(v)}
items=offline.items;totals();show(136)
</script></body></html>"""
    page=page.replace('href="paired.csv"','href="data:text/csv;base64,'+base64.b64encode((OUT/'paired.csv').read_bytes()).decode()+'"')
    m.atomic(OUT/'review.html',page.encode())
if __name__=='__main__':
    n=len(read(OUT/'summary.json'))
    build(n)
    print(n,'rounds packed')

