import bpy,sys,traceback
from mathutils import Vector
from pathlib import Path
assert "--factory-startup" in sys.argv and not bpy.data.filepath and not bpy.app.background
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
def run():
 try:
    assert b.plane=="VIEW"
    b.mirror=True
    b.brush_center=(3,2,25)
    for mode in ("ORTHO","PERSP"):
        for direction in [(1,0,0),(-1,0,0),(0,1,0),(0,-1,0),(0,0,1),(0,0,-1),(1,2,-3)]:
            rv.view_perspective=mode
            rv.view_location=b.brush_center
            rv.view_distance=55
            rv.view_rotation=Vector(direction).to_track_quat('-Z','Y')
            rv.update()
            basis=k.brush.drawing_basis(rv,b)
            x,y,n,c=basis
            q=Vector(k.brush.project(r,rv,(r.width/2+60,r.height/2+30),basis))
            assert (q-c).dot(x)>0 and (q-c).dot(y)>0 and abs((q-c).dot(n))<.001,(q,c,direction)
            snapped=k.brush.adjust(q,b,None,True,False,basis)
            stroke=k.brush.stroke([snapped],p,b,basis)
            pair=k.brush.copies(snapped,*stroke[2:])
            assert len(pair)==2 and abs(((Vector(pair[0])+Vector(pair[1]))*.5-c).dot(x))<.001
        print("PASS",mode,flush=True)
    b.mode="LIVE"
    d=k.brush.Drawing(bpy.context.scene)
    d.live_path(stroke)
    while d.pending: assert not d.tick()
    assert len(d.objects)==2,len(d.objects)
    print("PASS Live RCSA",flush=True)
    for b.plane in ["XY","XZ","YZ"]:
        basis=k.brush.drawing_basis(rv,b)
        q=k.brush.project(r,rv,(r.width/2,r.height/2),basis)
        assert abs(q[k.brush.AXES[b.plane][2]])<.001
    print("PASS manual",flush=True)
 except Exception: traceback.print_exc()
 bpy.ops.wm.quit_blender()
bpy.app.timers.register(run,first_interval=1)
