"""Attach the audited stall and passage counts to both completed views."""
from pathlib import Path
import json,hashlib,re
here=Path(__file__).resolve().parent
out=here/'identityHK100_final'
a=json.loads((out/'audit.json').read_bytes())
assert len(a['tree_events'])==100 and a['rounds']==100
for f,digest in a['files'].items():assert hashlib.sha256((out/f).read_bytes()).hexdigest()==digest
def pair(field):
    return ' → '.join(str(sum(row[k][field] for row in a['tree_events'])) for k in 'HK')
note=f'<div id="treeAudit" style="width:100%;color:#b3cde1">H → K　·　หยุดค้างใกล้ต้นไม้อย่างน้อย 1 วินาที <b class="warn">{pair("stalled")}</b> รอบ　·　จบรอบพ้นต้นไม้ <b class="bad">{pair("past")}</b> รอบ จาก 100 รอบ</div>'
for file in (here/'bypass.html',out/'review.html'):
    page=file.read_text(encoding='utf-8')
    marker='<div id="outcome"></div>'
    assert page.count(marker)==1
    page=re.sub('<div id="treeAudit".*?</div>','',page,count=1)
    page=page.replace(marker,note+marker)
    file.write_text(page,encoding='utf-8',newline='\n')
print(note)

