import bpy,addon_utils,sys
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
p.target=300
p.maximum=0
p.size=40
p.gap=0
p.center=(0,0,40)
s.frame_set(0)
kit.jobs.run_sync(kit.formation(p,False,wm))
ds=kit.selection.members(s)
for i,o in enumerate(ds):
    o.location=((i%20-9.5)*2.6,0,40+(i//20-7)*2.6)
    o.keyframe_insert(data_path="location",frame=0)
s.frame_set(0)
s.rcsa_safety_prox_dist=2
s.rcsa_safety_vel_xyz=1.8
s.render.fps=10
p.tool="9"
p.motion_amp=5
p.anim_start=0
p.anim_end=40
def run(preview):
    return kit.jobs.run_sync(kit.selection.motion(s,ds,p,preview))
p.motion_limit=False
assert "Blocked: speed" in run(True)
p.motion_limit=True
for kind in kit.selection.MOTIONS.split():
    p.motion_kind=kind
    result=run(True)
    print(result)
    assert result.startswith("Preview")
p.motion_kind="SINE_WAVE"
s.rcsa_safety_prox_dist=3
assert "Blocked" in run(False)
s.rcsa_safety_prox_dist=2
actions=[o.animation_data.action for o in ds]
steps=kit.selection.motion(s,ds,p,False)
for title,value in steps:
    if title.startswith("Baking"):
        steps.close()
        break
assert actions==[o.animation_data.action for o in ds]
assert run(False).startswith("Baked")
last=[o.location.copy() for o in ds]
peak=0.
for frame in range(1,41):
    s.frame_set(frame)
    peak=max(peak,max((o.location-v).length*10 for o,v in zip(ds,last)))
    last=[o.location.copy() for o in ds]
assert peak<=s.rcsa_safety_vel_xyz
print("PASS motion",peak)

