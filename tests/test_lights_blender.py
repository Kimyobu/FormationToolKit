import bpy,sys,addon_utils
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import formation_fix_rcsa as kit
kit.register()
rcsa=addon_utils.enable("RCSA_UI_Design_V1")
s=bpy.context.scene
p=s.formation_kit
s.frame_set(0)
p.tool="4"
p.target=300
p.gap=0
p.maximum=0
kit.jobs.run_sync(kit.formation(p,False,bpy.context.window_manager))
ds=kit.selection.members(s)
assert len(ds)==300
p.tool="11"
s.rcsa_light_start_frame=0
s.rcsa_light_end_frame=40
s.rcsa_color_1=(1,0,0,1)
s.rcsa_color_2=(0,0,1,1)
for i,o in enumerate(ds):
    o[kit.selection.GROUP]="A" if i<120 else "B"
p.fx_scope="A"
initial=[tuple(o.location) for o in ds]
actions=[o.animation_data.action for o in ds]
for name in kit.selection.LIGHTS.split():
    p.fx_kind=name
    assert kit.jobs.run_sync(kit.selection.light_bake(s,p,True)).startswith("Ready")
steps=kit.selection.light_bake(s,p,False)
next(steps)
steps.close()
assert actions==[o.animation_data.action for o in ds]
p.fx_kind="AURORA"
assert kit.jobs.run_sync(kit.selection.light_bake(s,p,False)).startswith("Baked")
assert all(o.animation_data.action==actions[k] for k,o in enumerate(ds) if k>=120)
assert initial==[tuple(o.location) for o in ds]
try: kit.jobs.run_sync(kit.selection.light_bake(s,p,False))
except ValueError: pass
else: raise AssertionError("Overwrite guard")
p.fx_replace=True
p.fx_scope="ALL"
p.fx_kind="RAINBOW"
print(kit.jobs.run_sync(kit.selection.light_bake(s,p,False)))
assert all(o.animation_data.action!=actions[k] for k,o in enumerate(ds) if k>=120)
print("PASS lights")

