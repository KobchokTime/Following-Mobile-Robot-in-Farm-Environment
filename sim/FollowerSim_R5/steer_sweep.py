import steer_probe as p
import concurrent.futures as cf
def test(pair):
    p.steering.SLOW,p.steering.BOOST=pair
    rows=[p.probe(j,s,True)[:3] for j,s in [(75,'straight'),(98,'straight'),(2,'slalom'),(44,'slalom'),(67,'bend'),(98,'bend')]]
    return pair,rows
if __name__=='__main__':
    with cf.ProcessPoolExecutor(4) as pool:
        for item in pool.map(test,[(.18,.8),(.1,.5),(.25,.4),(.32,1),(.05,1.4),(.16,1.6),(.21,.17),(.12,.27)]):
            print(item,flush=True)
