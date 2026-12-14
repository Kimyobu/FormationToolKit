import bpy,addon_utils,sys,time,json,ctypes,os
from pathlib import Path
root=sys.argv[-2]
sys.path.insert(0,str(Path(root).resolve()))
import formation_fix_rcsa as kit
kit.register()
addon_utils.enable("RCSA_UI_Design_V1")
s=bpy.context.scene
wm=bpy.context.window_manager
p=s.formation_kit
p.tool="4"
p.shape="CIRCLE"
p.gap=0
p.size=50
p.maximum=0
s.frame_set(0)
for num in map(int,sys.argv[-1].split(',')):
    p.target=num
    t=time.perf_counter()
    if hasattr(kit,"formation"):
        steps=kit.formation(p,False,wm)
        slices=[]
        while True:
            stamp=time.perf_counter()
            done=next(steps,None) is None
            slices.append(time.perf_counter()-stamp)
            if done:break
        print("SLICES",num,max(slices),len(slices),flush=True)
    else:
        kit.engine4(p,False,wm)
    wall=time.perf_counter()-t
    assert s.rcsa_drones_collection and len(s.rcsa_drones_collection.all_objects)==num,wm.formation_status
    buf=(ctypes.c_size_t*12)()
    ctypes.windll.psapi.GetProcessMemoryInfo(ctypes.c_void_p(-1),ctypes.byref(buf),ctypes.sizeof(buf))
    print("RESULT",num,wall,buf[1]/1048576,flush=True)
    bpy.data.batch_remove(ids=list(s.rcsa_drones_collection.all_objects))
    bpy.context.view_layer.update()
