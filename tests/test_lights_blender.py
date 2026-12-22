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
assert not p.fx_gradient
assert p.fx_palette and p.repair_precision and p.radius==1 and s.drone_brush.mode=='LIVE'
p.fx_palette=False
p.fx_gradient=True
ramp=rcsa.color_ramp.ensure_custom_ramp(s).color_ramp
while len(ramp.elements)>2: ramp.elements.remove(ramp.elements[1])
ramp.elements[0].color=(1,0,0,1)
ramp.elements[-1].color=(0,0,1,1)
ramp.elements.new(.5).color=(0,1,0,1)
ramp.interpolation="CONSTANT"
for name in kit.selection.LIGHTS.split():
    p.fx_kind=name
    assert "3 stops" in kit.jobs.run_sync(kit.selection.light_bake(s,p,True))
p.fx_kind="RAINBOW"
p.fx_scope="A"
before=kit.jobs.fingerprint(s)
ramp.interpolation="LINEAR"
assert kit.jobs.fingerprint(s)!=before
kit.jobs.run_sync(kit.selection.light_bake(s,p,False))
import numpy as np
pts=np.array([tuple(o.matrix_world.translation) for o in ds[:120]])
phase=(pts[0,0]-pts[:,0].mean())/np.ptp(pts,axis=0).max()*p.fx_bands
for frame in range(41):
    s.frame_set(frame)
    assert np.allclose(ds[0].color[:3],ramp.evaluate((phase+frame/40)%1)[:3],atol=1e-5)
print("PASS lights and custom gradient")
assert bpy.ops.formation_fix.ramp(action="SAVE")=={'FINISHED'}
p.fx_palette=True
shared=rcsa.get_active_color_ramp(s).color_ramp
assert np.allclose(shared.evaluate(.5),(0,1,0,1))
bpy.ops.formation_fix.ramp(action="FLIP",palette=True)
assert np.allclose(shared.evaluate(0),(0,0,1,1))
assert np.allclose(ramp.evaluate(0),(1,0,0,1))
kit.jobs.run_sync(kit.selection.light_bake(s,p,False))
for frame in range(41):
    s.frame_set(frame)
    assert np.allclose(ds[0].color[:3],shared.evaluate((phase+frame/40)%1)[:3],atol=1e-5)
bpy.ops.formation_fix.ramp(action="LOAD",palette=True)
bpy.ops.formation_fix.ramp(action="RESET",palette=True)
assert np.allclose(shared.evaluate(.5),(.5,.5,.5,1))
assert np.allclose(ramp.evaluate(0),(0,0,1,1))
print("PASS shared palettes")
