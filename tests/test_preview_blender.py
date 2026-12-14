"""Regression for reusing and replacing a preview with 300 objects."""
import sys,bpy,addon_utils
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import formation_fix_rcsa as kit
kit.register()
addon_utils.enable("RCSA_UI_Design_V1")
s=bpy.context.scene
p=s.formation_kit
wm=bpy.context.window_manager
p.tool="4"
p.shape="CIRCLE"
p.target=300
p.size=40
p.gap=0
p.maximum=0
p.fix_selected=True
p.optimize_assignment=False
s.rcsa_safety_prox_dist=.2
s.rcsa_safety_vel_xyz=2
s.render.fps=10
def create():
    for t,x in [(0,0),(10,5)]:
        s.frame_set(t)
        p.center=(x,0,30)
        kit.jobs.run_sync(kit.formation(p,False,wm))
        assert kit.suggestion is None
    s.frame_set(3)
def run(apply=False):
    bpy.ops.formation_fix.run(preview=not apply,suggested=apply)
    print("RESULT",wm.formation_status,flush=True)
    return wm.formation_status
create()
assert "Preview" in run() and kit.suggestion
s.frame_set(7)
assert run(True).startswith("0-10 ->") and not kit.suggestion
bpy.data.batch_remove(ids=list(s.rcsa_drones_collection.all_objects))
create()
assert "Preview" in run() and kit.suggestion
s.rcsa_safety_vel_xyz=1.8
assert "Speed or spacing changed" in run(True) and kit.suggestion
old=list(s.rcsa_drones_collection.all_objects)
for o in old:
    new=o.copy()
    new.animation_data.action=o.animation_data.action.copy()
    s.rcsa_drones_collection.objects.link(new)
bpy.data.batch_remove(ids=old)
bpy.context.view_layer.update()
for o in s.rcsa_drones_collection.all_objects: o.select_set(True)
assert "Drone set changed" in run(True) and kit.suggestion
s.frame_set(5)
assert run(True).startswith("0-10 ->")
print("PASS preview lifecycle")
