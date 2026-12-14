import sys
from pathlib import Path
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"formation_fix_rcsa"))
from spatial import candidates,nearest
from timeline import closest,plan

rng=np.random.default_rng(124)
for n in (2,120,192,501):
    for scale in (0,.4,50):
        a=rng.uniform(-20,20,(n,3))
        b=a+rng.normal(size=a.shape)*scale
        b[:2]=a[1::-1]
        x,y=np.triu_indices(n,1)
        distances=closest(a[x]-a[y],b[x]-b[y])[0]
        found=set()
        for i,j in candidates(a,b,1.8):
            assert not found.intersection(zip(i,j))
            found.update(zip(i,j))
        assert set(zip(x[distances<1.8],y[distances<1.8]))<=found
        assert np.isclose(nearest(a),np.linalg.norm(a[x]-a[y],axis=1).min())
        obstacles=a[::-1]+.2
        end=obstacles+.4
        found=set()
        for i,j in candidates(a,b,1.8,(obstacles,end)):
            found.update(zip(i,j))
        x,y=np.indices((n,n)).reshape(2,-1)
        mask=closest(a[x]-obstacles[y],b[x]-end[y])[0]<1.8
        assert set(zip(x[mask],y[mask]))<=found
class Box:
    def outside(self,p): return 0
a=np.array([[-5.,0,0],[5.,0,0]])
assert plan(np.empty((0,3)),None,0,1,a,a[::-1],Box(),1.8,20) is None
assert plan(np.zeros((1,3)),None,0,1,a[:1],-a[:1],Box(),1.8,20) is None
print("PASS exhaustive comparison and impossible crossings")
