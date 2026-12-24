"""Transport-only guard. Reject camera drift before inference or saving a round."""
from p_run import *
class Matched(Run):
    def step(self,num,idx,images):
        if self.cond and self.cond['round']==num and idx==self.idx and not self.error:
            for s in scenes:
                if idx and s=='tree':continue
                if hashlib.sha256(images[s]).hexdigest()!=self.expected[s][idx//4][0]:
                    print('camera mismatch',num,idx,s,flush=True)
                    self.reset()
                    return dict(error=f'Camera mismatch #{num}/{idx}/{s}')
        return super().step(num,idx,images)

if __name__=='__main__':
    class Local(m.ThreadingHTTPServer):
        allow_reuse_address=False
    server=Local(('127.0.0.1',m.PORT),API)
    cfg=protocol()
    m.ORDER=scenes
    m.initialize=init
    m.run=Matched(cfg)
    print(m.URL,len(m.run.history),flush=True)
    if '--open' in sys.argv:webbrowser.open(m.URL)
    try:server.serve_forever()
    finally:
        for p in m.run.pools.values():p.shutdown()
        server.server_close()

