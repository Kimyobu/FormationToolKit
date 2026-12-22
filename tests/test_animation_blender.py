import sys, bpy, addon_utils
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import formation_fix_rcsa as kit
kit.register()
addon_utils.enable("RCSA_UI_Design_V1")
s=bpy.context.scene
wm=bpy.context.window_manager
p=s.formation_kit
p.tool="4"
p.target=300
p.maximum=0
p.gap=0
p.size=40
s.rcsa_safety_prox_dist=.2
for t,x in [(0,0),(40,10)]:
    s.frame_set(t)
    p.center=(x,0,30)
    kit.jobs.run_sync(kit.formation(p,False,wm))
p.tool="9"
run=bpy.ops.formation_fix.animation_tool
assert run(action="ANALYZE")=={'FINISHED'}
print(wm.formation_status)
assert "300 drones" in wm.formation_status
run(action="SPLIT")
run(action="SELECT",group="A")
assert len(bpy.context.selected_objects)==120
ds=kit.selection.members(s)
s.frame_set(20)
pose=[tuple(o.location) for o in ds]
base=[tuple(o.color) for o in ds]
steps=kit.selection.fade(s,ds,0,40,"A","B")
next(steps)
steps.close()
assert [tuple(o.color) for o in ds]==base
assert run(action="FADE")=={'FINISHED'},wm.formation_status
assert [tuple(o.location) for o in ds]==pose
for t in (0,20,40):
    s.frame_set(t)
    for o,c in zip(ds,base):
        f=t/40 if o[kit.selection.GROUP]=="B" else 1-t/40
        assert all(abs(o.color[i]-c[i]*f)<1e-5 for i in range(3))
run(action="SET",group="C")
run(action="SELECT",group="C")
assert len(bpy.context.selected_objects)==120
print("PASS 300 drones, analysis, split, selection, cancel and RGB fade")
