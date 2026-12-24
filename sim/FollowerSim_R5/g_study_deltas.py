"""Export within-seed contrasts, preserving the original trial result table."""
from g_study import OUT,ARMS,SC,c,read,m
import csv,io

def main():
    rows=c.h.read(OUT/'summary.json')
    audit=c.h.read(OUT/'audit.json')
    assert len(rows)==100 and m.digest(OUT/'summary.json')==audit['files']['summary.json']
    fields=['passed','switches','correct_pct','lost_s','hold_s','far_hold_s','coverage','rmse','overlap']
    buf=io.StringIO()
    w=csv.writer(buf)
    w.writerow(['round','seed','scene','disabled',*['delta_'+k for k in fields],'G_min_trunk_m','variant_min_trunk_m','variant_closest_at_s'])
    for i,(row,cond,evt) in enumerate(zip(rows,c.plan(),audit['tree_min_gap_and_time']),1):
        for s in SC:
            for a in ARMS:
                w.writerow([i,cond['seed'],s,a,*[round(row[a][s][k]-row['G'][s][k],9) for k in fields],
                            *([evt['G'][0],*evt[a]] if s=='tree' else ['']*3)])
    data=buf.getvalue()
    table=list(csv.DictReader(io.StringIO(data)))
    assert len(table)==900
    for a in ARMS:
        z=[v for v in table if v['disabled']==a and v['scene']=='tree']
        assert len({v['seed'] for v in z})==100
        for k in ('lost_s','far_hold_s','coverage','rmse'):
            assert abs(sum(float(v['delta_'+k]) for v in z)/100-audit['summary'][a]['tree']['paired'][k]['mean'])<1e-8
    m.atomic(OUT/'paired_deltas.csv',data.encode('utf-8-sig'))
    print('Verified 900 paired deltas')
if __name__=='__main__':main()
