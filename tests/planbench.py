import time,sys,ctypes,numpy as np
from pathlib import Path
sys.path.insert(0,str(Path(sys.argv[1],"formation_fix_rcsa").resolve()))
import timeline
class Box:
    def outside(self,p):return 0
n=int(sys.argv[2])
a=np.array([(i%45*2.,i//45*2.,15.) for i in range(n)])
b=a+[1,0,1]
t=time.perf_counter()
if hasattr(timeline,"candidates"):
    result=timeline.plan(np.empty((0,3)),None,0,60,a,b,Box(),1.8,0.5)
else:
    result=timeline.plan(None,[],0,60,a,b,Box(),1.8,0.5)
elapsed=time.perf_counter()-t
buf=(ctypes.c_size_t*12)()
assert ctypes.windll.psapi.GetProcessMemoryInfo(ctypes.c_void_p(-1),ctypes.byref(buf),ctypes.sizeof(buf))
print(n,round(elapsed,4),round(buf[1]/1048576,1),result[2:])
