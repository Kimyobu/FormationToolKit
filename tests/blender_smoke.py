import sys,time,bpy,addon_utils
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import formation_fix_rcsa as kit
kit.register()
addon_utils.enable("RCSA_UI_Design_V1")
s=bpy.context.scene
wm=bpy.context.window_manager
p=s.formation_kit
p.tool="4"
p.shape="CIRCLE"
p.gap=0
p.size=40
p.maximum=0
p.target=12
p.center=(0,0,30)
s.frame_set(0)
def apply():
    return kit.formation(p,False,wm)
def stop(steps,label):
    for stage,value in steps:
        if stage.startswith(label):
            steps.close()
            return
        time.sleep(.02)
    raise AssertionError(label)
stop(apply(),"Applying")
kit.jobs.run_sync(apply())
ds=list(s.rcsa_drones_collection.all_objects)
assert len(ds)==12 and len({o.data for o in ds})==1
s.frame_set(60)
p.center=(1,0,30)
def state():
    return [(o.animation_data.action,tuple(o.location),tuple(o.color)) for o in ds]
before=state()
stop(apply(),"Applying")
assert state()==before
kit.jobs.run_sync(apply())
s.frame_set(30)
before=state()
print(kit.fix(True,"KEEP"))
assert state()==before
stop(kit.fix_steps(False,"KEEP"),"Solving")
stop(kit.fix_steps(False,"KEEP"),"Writing")
assert state()==before
steps=kit.fix_steps(False,"KEEP")
for stage,value in steps:
    if stage.startswith("Solving"):
        s.frame_end+=1
        break
assert "Scene changed" in kit.jobs.run_sync(steps)
for selected,locked in [(False,True),(False,False),(True,True)]:
    p.fix_selected=selected
    p.fix_keep_frames=locked
    for obj in ds: obj.select_set(obj==ds[0])
    msg=kit.fix(False,"STRETCH")
    print(msg)
    assert "Area OK" in msg
print("PASS smoke")

s.frame_set(0)
p.fix_selected=False
p.file=str(Path(kit.__file__).with_name("Example_Arrow.png"))
p.image_mode="EDGE"
p.model_mode="SURFACE"
p.background="WHITE"
p.pixels=1
for tool in "12345":
    p.tool=tool
    if tool=="5":
        cube=bpy.data.objects["Cube"]
        bpy.context.view_layer.objects.active=cube
        cube.select_set(True)
    wm.formation_status=""
    kit.jobs.run_sync(apply())
    assert wm.formation_status.startswith("Reuse"),(tool,wm.formation_status)
print("PASS all builders")

import numpy as np
p.selected_only=True
p.selection_center=True
p.as_is=True
p.center=(20,15,60)
bpy.context.view_layer.objects.active=cube
cube.select_set(True)
chosen=ds[:6]
for obj in ds:
    obj.select_set(obj in chosen)
def centroid():
    return np.mean([tuple(o.matrix_world.translation) for o in chosen],axis=0)
origin=centroid()
rest=state()[6:]
for tool in ("5","4"):
    p.tool=tool
    p.size=4
    kit.jobs.run_sync(apply())
    assert wm.formation_status.startswith("Keyed"),wm.formation_status
    assert np.allclose(centroid(),origin,atol=1e-5,rtol=0)
    assert state()[6:]==rest
p.size=1000
before=state()
kit.jobs.run_sync(apply())
assert "Outside flight area" in wm.formation_status and state()==before
p.size=4
p.selection_center=False
p.center=(0,0,30)
kit.jobs.run_sync(apply())
assert np.allclose(centroid(),p.center,atol=1e-5)
print("PASS preserve center, boundary refusal and manual placement")
