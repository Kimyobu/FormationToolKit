"""Run in factory-startup Blender with RCSA EDU installed."""
import sys,bpy,addon_utils
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import formation_fix_rcsa as kit
kit.register()
addon_utils.enable("RCSA_UI_Design_V1")
s=bpy.context.scene
wm=bpy.context.window_manager
p=s.formation_kit
s.frame_set(0)
s.render.fps=10
s.rcsa_safety_prox_dist=2
s.rcsa_safety_vel_xyz=1.8
p.tool="4"
p.shape="CIRCLE"
p.target=12
p.size=15
p.center=(0,0,30)
p.gap=.5
op=bpy.ops.formation_fix.suggest
def find():
    res=op(apply_inputs=False)
    print(res,wm.formation_status,flush=True)
    assert kit.jobs.proposal,wm.formation_status
def accept():
    assert op(apply_inputs=True)=={'FINISHED'},wm.formation_status
find()
assert p.gap==.5
accept()
assert p.gap>=2 and not kit.selection.members(s)
p.gap=3
kit.jobs.run_sync(kit.formation(p,False,wm))
ds=kit.selection.members(s)
def snapshot():
    return [(o.session_uid,tuple(o.location),tuple(o.color),o.animation_data.action.as_pointer(),
        tuple(tuple(tuple(k.co) for k in fc.keyframe_points) for fc in kit.timeline.curves(o))) for o in ds]
original=snapshot()
p.tool="9"
p.motion_amp=8
find()
assert p.motion_amp==8
p.motion_cycles=2
assert op(apply_inputs=True)=={'CANCELLED'} and p.motion_amp==8
find()
accept()
assert 0<p.motion_amp<8 and p.anim_end==40 and p.motion_cycles==2
assert kit.jobs.run_sync(kit.selection.motion(s,ds,p,True)).startswith("Preview")
assert snapshot()==original
p.motion_axis="X"
p.motion_cycles=1
p.motion_amp=.65
s.rcsa_safety_prox_dist=2.999
assert "Blocked" in kit.jobs.run_sync(kit.selection.motion(s,ds,p,True))
find()
accept()
assert kit.jobs.run_sync(kit.selection.motion(s,ds,p,True)).startswith("Preview")
assert snapshot()==original
assert p.motion_axis=="X" and 0<p.motion_amp<.65
s.rcsa_safety_prox_dist=2
p.tool="8"
p.gap=1
find()
accept()
assert p.gap>=2
p.tool="10"
p.anim_count=120
find()
accept()
assert p.anim_count==11
bpy.ops.formation_fix.animation_tool(action="SPLIT")
p.anim_to="A"
find()
accept()
assert p.anim_to=="B" and snapshot()==original
for o in ds:
    o.location.x+=7
    o.keyframe_insert(data_path="location",frame=10)
s.frame_set(5)
p.tool="7"
p.fix_keep_frames=True
p.optimize_assignment=False
original=snapshot()
find()
assert p.fix_keep_frames and not kit.suggestion
accept()
assert not p.fix_keep_frames and p.fix_duration>=39 and snapshot()==original
print("PASS settings only")
