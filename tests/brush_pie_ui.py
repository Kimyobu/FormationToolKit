import bpy,sys,traceback
from mathutils import Vector
from pathlib import Path
assert "--enable-event-simulate" in sys.argv and "--factory-startup" in sys.argv and not bpy.data.filepath and not bpy.app.background
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import formation_fix_rcsa as k
k.register()
import addon_utils
addon_utils.enable("RCSA_UI_Design_V1")
a=next(a for a in bpy.context.screen.areas if a.type=='VIEW_3D')
r=next(r for r in a.regions if r.type=="WINDOW")
rv=a.spaces.active.region_3d
b=bpy.context.scene.drone_brush
p=bpy.context.scene.formation_kit
p.tool="8"
w=bpy.context.window
x,y=r.x+r.width//2,r.y+r.height//2
seen=[]
def hook(self,context): seen.append(True)
bpy.types.VIEW3D_MT_view_pie.append(hook)
def key(t,v="PRESS"): w.event_simulate(type=t,value=v,x=x,y=y)
def steps():
    rv.view_rotation=Vector((1,0,0)).to_track_quat("-Z","Y")
    key("ESC")
    yield .5
    with bpy.context.temp_override(area=a,region=r):
        print(bpy.ops.formation_fix.draw("INVOKE_DEFAULT"),flush=True)
    yield .4
    assert k.brush.ACTIVE
    key("ACCENT_GRAVE")
    yield .35
    key("ACCENT_GRAVE","RELEASE")
    yield .3
    print("menu",bool(seen),"active",bool(k.brush.ACTIVE),flush=True)
    assert seen
    key("NUMPAD_1")
    yield .7
    print("view",rv.view_rotation,"active",bool(k.brush.ACTIVE),flush=True)
    assert k.brush.ACTIVE
    assert (rv.view_rotation @ Vector((0,0,-1))).y>.999
    print("PASS view pie during drawing",flush=True)
it=steps()
def tick():
    try: return next(it)
    except StopIteration: pass
    except Exception: traceback.print_exc()
    bpy.ops.wm.quit_blender()
bpy.app.timers.register(tick,first_interval=1)
