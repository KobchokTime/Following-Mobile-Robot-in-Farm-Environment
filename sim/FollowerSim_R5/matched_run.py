"""Resume PMN with exact first camera inputs, keeping the first run intact."""
import hashlib
import shutil
import preview_run as r

original = r.OUT
r.OUT = r.m.BASE = r.HERE/'identityPMN100_matched'
r.m.PORT = 8923
r.m.URL = 'http://127.0.0.1:8923'

def prepare():
    manifest = r.c.h.read(original/'manifest.json')
    if manifest != r.protocol():
        raise ValueError('Protocol mismatch')
    r.OUT.mkdir(exist_ok=True)
    # The timing discontinuity began during round 57. Repeat it in full, too.
    for i in range(1,57):
        src = original/f'{i:03}.json.gz'
        dest = r.OUT/src.name
        if not dest.exists():
            rec = r.raw(original,i)
            for root in (r.prev.prev.OUT, r.prev.OUT):
                base = r.raw(root,i)
                assert base['summary']['condition']==rec['summary']['condition']==manifest['plan'][i-1]
                for s in r.c.SCENES:
                    assert base['frames'][s][0][35]==rec['frames'][s][0][35]
                    assert base['detections'][s][0]==rec['detections'][s][0]
            shutil.copyfile(src,dest)
        assert r.m.digest(src)==r.m.digest(dest)

class Verified(r.Run):
    def step(self,num,idx,images):
        if idx == self.idx == 0 and self.cond and self.cond['round']==num and not self.paused:
            expected = r.raw(r.prev.OUT,num)['detections']
            mismatch = [s for s in r.c.SCENES if hashlib.sha256(images[s]).hexdigest()!=expected[s][0][0]]
            if mismatch:
                msg = f'Camera mismatch #{num} {mismatch}. Restore original rendering and reload.'
                print(msg,flush=True)
                return dict(error=msg)
        return super().step(num,idx,images)

if __name__=='__main__':
    prepare()
    r.Run=Verified
    r.main()

