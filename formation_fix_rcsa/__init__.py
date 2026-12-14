bl_info = {
    "name": "RCSA Formation Toolkit",
    "author": "Codex",
    "version": (3, 7, 0),
    "blender": (5, 3, 0),
    "location": "3D Viewport > Sidebar > Formation",
    "description": "Reshape selected RCSA drones and key their positions on the current frame",
    "category": "Animation",
}
import bpy, math
import numpy as np
from . import selection

class FlightBox:
    def __init__(self,s):
        obj=s.rcsa_safety_boundary_object or bpy.data.objects.get("Area_Flight")
        self.error=""
        self.mat=np.eye(3)
        self.origin=np.zeros(3)
        if obj:
            if obj.animation_data or obj.parent or obj.constraints or obj.modifiers or getattr(obj.data,'shape_keys',None):
                self.error="Use a static flight boundary"
                return
            m=np.array(obj.matrix_world)
            self.mat=m[:3,:3].T
            self.origin=m[:3,3]
            c=np.array(obj.bound_box)
            lo,hi=c.min(0),c.max(0)
        else:
            x,y=s.rcsa_safety_area_x,s.rcsa_safety_area_y
            lo=np.array([-x,-y,s.rcsa_safety_alt_min])
            hi=np.array([x,y,2*s.rcsa_safety_alt_max])
        self.inv=np.linalg.inv(self.mat)
        margin=(s.formation_kit.margin+0.00005)*np.linalg.norm(self.inv,axis=0)
        self.lo,self.hi=lo+margin,hi-margin
        if np.any(self.hi<=self.lo): self.error="Check flight area dimensions or margin"

    def local(self,p):
        return (np.asarray(p)-self.origin)@self.inv

    def world(self,q):
        return q@self.mat+self.origin

    def outside(self,p):
        q=self.local(p)
        return int(np.any((q<self.lo-0.00002)|(q>self.hi+0.00002),axis=-1).sum())

    def constrain(self,p):
        q=self.local(p)
        low=self.lo-q.min(0)
        high=self.hi-q.max(0)
        shift=np.where(low<=high,np.clip(0,low,high),(low+high)/2)
        return self.world(np.clip(q+shift,self.lo,self.hi))

    def fit_pose(self,p,gap):
        p=np.asarray(p,dtype=float)
        if not self.outside(p): return p
        q=self.local(p)
        factor=min(1.,float(((self.hi-self.lo)/np.maximum(np.ptp(q,axis=0),1e-10)).min()))
        if factor<0.88 or (factor<1 and gap<=0): return None
        a=self.constrain((p-p.mean(0))*factor+p.mean(0))
        if factor>=1 or len(a)<2: return a
        i,j=np.triu_indices(len(a),1)
        rng=np.random.default_rng(12)
        a+=rng.normal(size=a.shape)*np.minimum(np.ptp(a,axis=0),1)*gap*.008
        a=self.world(np.clip(self.local(a),self.lo,self.hi))
        for step in range(450):
            if step%10==0:
                mask=np.linalg.norm(a[i]-a[j],axis=1)<1.6*gap
                u,v=i[mask],j[mask]
            d=a[u]-a[v]
            length=np.linalg.norm(d,axis=1)
            near=length<gap+0.002
            if not near.any(): break
            push=d[near]*(((gap+.003)/np.maximum(length[near],1e-12)-1)*.48)[:,None]
            np.add.at(a,u[near],push)
            np.add.at(a,v[near],-push)
            a=self.world(np.clip(self.local(a),self.lo,self.hi))
        a=a.astype(np.float32).astype(float)
        if self.outside(a) or np.linalg.norm(a[i]-a[j],axis=1).min()<gap: return None
        return a


def fix(PREVIEW_ONLY, LIGHT_MODE):

    s=bpy.context.scene
    from . import timeline
    settings=s.formation_kit
    selected=settings.fix_selected
    locked=settings.fix_keep_frames
    coll=s.rcsa_drones_collection
    if not coll: return "Choose an RCSA Target Folder"
    ds=[o for o in coll.all_objects if getattr(getattr(o,'rcsa',None),'is_drone',False)]
    fixed=[]
    if selected:
        ds,fixed=selection.partition(bpy.context,ds)
    fps=s.render.fps/s.render.fps_base
    limit=s.rcsa_safety_vel_xyz
    gap=s.rcsa_safety_prox_dist
    if any(o.children for o in ds): return "Use drones without child objects"
    if not ds or any(o.parent or o.constraints or o.library or o.delta_location.length>1e-7
                     or not o.animation_data or not o.animation_data.action
                     or o.animation_data.drivers or o.animation_data.nla_tracks for o in ds):
        return "Need simple animated drones with location keys"
    if any(len(o.users_scene)!=1 for o in ds): return "Drones must belong to one scene"
    if any(o.animation_data.action.library or
           o.animation_data.action.users-int(o.animation_data.action.use_fake_user)>1 for o in ds):
        return "Use editable, single-user actions for the drones to fix"
    curves=timeline.curves
    if LIGHT_MODE not in {"KEEP","STRETCH"}:
        return "Choose KEEP or STRETCH"
    cursor=s.frame_current
    tracks=[curves(o) for o in ds]
    if len({o.animation_data.action.as_pointer() for o in ds})!=len(ds):
        return "Use independent actions for drones"
    if min(limit,gap)<=0:
        return "Check RCSA speed and distance"
    times=None
    for track in tracks:
        loc=[f for f in track if f.data_path=='location']
        if sorted(f.array_index for f in loc)!=[0,1,2] or any(f.lock or f.mute or (f.group and f.group.lock) or f.modifiers or f.sampled_points for f in track):
            return "Need editable XYZ curves without modifiers"
        for f in loc:
            keys=tuple(k.co.x for k in f.keyframe_points)
            if times is None: times=keys
            if times!=keys or any(int(t)!=t for t in keys):
                return "XYZ keys must match across drones being fixed"
    if not times or len(times)<2 or not times[0]<=cursor<=times[-1]:
        return "Place playhead between two location keys"
    index=min(len(times)-2,int(np.searchsorted(times,cursor,side='right'))-1)
    start,end=map(int,times[index:index+2])
    i,j=np.triu_indices(len(ds),1)
    def pose(t):
        s.frame_set(t)
        return np.array([tuple(o.location) for o in ds])
    A=pose(start)
    B=pose(end)
    box=FlightBox(s)
    if box.error: return box.error
    adjusted=box.outside(A)+box.outside(B)
    if selected or locked or len(ds)==1:
        if adjusted: return "Endpoint outside flight area. Keys unchanged."
        if len(i) and min(timeline.norm(row[i]-row[j]).min() for row in (A,B))<gap:
            return "Endpoint spacing too small. Keys unchanged."
        duration=end-start
        required=math.ceil(float(timeline.norm(B-A).max())*fps/limit)
        if locked and required>duration:
            return f"Need at least {required} frames for speed. Have {duration}. Keys unchanged."
        span=max(duration,required)
        solution=None
        for attempt in range(1 if locked else 4):
            if max(s.frame_end,times[-1])+span-duration>1048574:
                return "Timeline too long. Keys unchanged."
            solution=timeline.plan(s,fixed,start,span,A,B,box,gap,limit/fps)
            if solution: break
            span=max(span+2,math.ceil(span*1.25))
        if not solution:
            return f"No valid path found for {start}-{end}. Check spacing or duration. Keys unchanged."
        frames,P,minimum,ratio=solution
        delta=frames[-1]-end
        distance=f"{minimum:.5f} m" if math.isfinite(minimum) else "no pairs"
        report=(f"{start}-{end} -> {start}-{frames[-1]} | shift +{delta} | "
                f"{len(ds)} edited, {len(fixed)} read-only | {ratio*limit:.4f} m/s | {distance}")
        if selected and fixed:
            report+=" | Moving neighbors sampled every 0.25 frame | Selected pairs and neighbors only"
    else:
        A,B=box.fit_pose(A,gap),box.fit_pose(B,gap)
        if A is None or B is None: return "Endpoint too large. Change layout first."

        norm=lambda x:np.linalg.norm(x,axis=-1)
        dot=lambda x,y:np.einsum('ij,ij->i',x,y)
        if min(norm(P[i]-P[j]).min() for P in (A,B))<gap:
            return "Endpoint spacing is below RCSA minimum"
        reverse = np.ptp(A,axis=0).max()>np.ptp(B,axis=0).max()
        # เผื่อระยะก่อนเปลี่ยนรูป คงตำแหน่งจริงที่คีย์ซ้ายและขวา
        X,Y=(B,A) if reverse else (A,B)
        P=np.linspace(X+(X-X.mean(0))*0.12,Y+(Y-Y.mean(0))*0.12,9)
        for h in range(1,len(P)-1):
            P[h]+=(P[h]-P[h].mean(axis=0))*0.22*np.sin(np.pi*h/(len(P)-1))
        # หาเวลาที่แต่ละคู่ใกล้ที่สุดในช่วงเส้นตรง ปรับเฉพาะจุดพัก
        P=np.array([box.constrain(row) for row in P])
        rng=np.random.default_rng(19)
        for repeat in range(180):
            minimum=1e10
            for h in range(len(P)-1):
                u=P[h,i]-P[h,j]
                v=P[h+1,i]-P[h+1,j]-u
                t=np.clip(-dot(u,v)/np.maximum(dot(v,v),1e-15),0,1)
                vec=u+t[:,None]*v
                d=norm(vec)
                minimum=min(minimum,d.min())
                weight=(1-t)*(h>0)+t*(h+1<len(P)-1)
                target=gap+0.05*weight
                ids=np.where(d<target)[0]
                if not len(ids): continue
                a=(1-t[ids])*(h>0)
                b=t[ids]*(h+1<len(P)-1)
                direction=vec[ids]/np.maximum(d[ids,None],1e-10)
                zero=d[ids]<1e-10
                if zero.any():
                    perp=np.cross(v[ids[zero]],rng.normal(size=(zero.sum(),3)))
                    direction[zero]=perp/np.maximum(norm(perp)[:,None],1e-10)
                push=direction*((target[ids]-d[ids])*0.55/np.maximum(a*a+b*b,1e-10))[:,None]
                for r,w in [(h,a),(h+1,b)]:
                    np.add.at(P[r],i[ids],push*w[:,None])
                    np.add.at(P[r],j[ids],-push*w[:,None])
            outside=box.outside(P)
            if outside:
                P=box.world(np.clip(box.local(P),box.lo,box.hi))
            elif minimum>=gap+1e-6: break
        # ตรวจค่าที่ Blender จะเก็บจริง รวมจุดใกล้สุดระหว่างเฟรม
        if reverse: P=P[::-1]
        P=np.concatenate((A[None],P,B[None]))
        P=P.astype(np.float32).astype(float)
        if box.outside(P): return "Outside area. Keys unchanged."
        minimum=math.inf
        for left,right in zip(P,P[1:]):
            u=left[i]-left[j]
            v=right[i]-right[j]-u
            t=np.clip(-dot(u,v)/np.maximum(dot(v,v),1e-15),0,1)
            minimum=min(minimum,float(norm(u+t[:,None]*v).min()))
        if not np.isfinite(P).all() or minimum<gap-1e-8:
            return f"No solution for {start}-{end}. Keys unchanged."
        spans=np.maximum(1,np.ceil(norm(np.diff(P,axis=0)).max(axis=1)*fps/(limit*0.96))).astype(int)
        slack=max(0,end-start-int(spans.sum()))
        spans+=slack//len(spans)
        spans[:slack%len(spans)]+=1
        frames=[start]+(start+spans.cumsum()).tolist()
        delta=frames[-1]-end
        if max(s.frame_end,times[-1])+delta>1048574:
            return "Timeline too long"
        peak=float((norm(np.diff(P,axis=0)).max(axis=1)*fps/spans).max())
        report=f"{start}-{end} -> {start}-{frames[-1]} | shift +{delta} | {peak:.3f} m/s | {minimum:.6f} m"
    def light_time(t):
        if t<=start: return t
        if t>=end: return t+delta
        mapped=start+(t-start)*(frames[-1]-start)/(end-start)
        return round(mapped) if float(t).is_integer() else mapped
    report+=f" | Area OK, adjusted endpoints: {adjusted}"
    light_count=sum(len(f.keyframe_points) for track in tracks for f in track if f.data_path=="color")
    report+=f" | Light {LIGHT_MODE if delta else 'KEEP'}: {light_count}"
    if PREVIEW_ONLY: return "Preview "+report
    if delta and any(k.co.x+delta>1048574 for track in tracks for f in track for k in f.keyframe_points):
        return "Later keys exceed timeline limit. Keys unchanged."
    for idx,track in enumerate(tracks):
        for f in track:
            if not delta and f.data_path!="location": continue
            if f.data_path=="color" and LIGHT_MODE=="KEEP":
                continue
            for k in reversed(list(f.keyframe_points)):
                x=k.co.x
                if f.data_path=="color":
                    shift=light_time(x)-x
                elif x>=end:
                    shift=delta
                elif x>start:
                    shift=delta*(x-start)/(end-start)
                else:
                    shift=0
                if shift:
                    l,r=k.handle_left.x,k.handle_right.x
                    k.co.x=x+shift
                    k.handle_left.x=l+shift
                    k.handle_right.x=r+shift
                if f.data_path=="location" and x in (start,end):
                    k.co.y=float(P[0 if x==start else -1,idx,f.array_index])
                if x==start and f.data_path=='location':
                    k.interpolation='LINEAR'
            f.update()
            if f.data_path=='location':
                for frame,point in zip(frames[1:-1],P[1:-1]):
                    key=f.keyframe_points.insert(frame,float(point[idx,f.array_index]))
                    key.interpolation='LINEAR'
                f.update()
    if not delta: return report
    if not selected and LIGHT_MODE=="STRETCH" and light_count:
        lo,hi=s.rcsa_light_start_frame,s.rcsa_light_end_frame
        s.rcsa_light_end_frame=int(light_time(hi))
        s.rcsa_light_start_frame=int(light_time(lo))
    s.frame_end=max(s.frame_end+(0 if selected else delta),int(times[-1])+delta)
    return report


class FORMATION_OT_fix(bpy.types.Operator):
    bl_idname="formation_fix.run"
    bl_label="Fix Timeline"
    bl_description="แก้เส้นทางระหว่างคีย์ตำแหน่งสองจุดที่คร่อมเฟรมปัจจุบัน ตามโหมดการเลือกและเวลา"
    bl_options={'UNDO'}
    preview: bpy.props.BoolProperty(default=True)

    def execute(self,context):
        scene=context.scene
        wm=context.window_manager
        t=scene.frame_current
        sub=scene.frame_subframe
        try:
            message=fix(self.preview,wm.formation_light)
        except Exception as exc:
            message="Stopped: "+str(exc)
        finally:
            scene.frame_set(t,subframe=sub)
        wm.formation_status=message
        print(message)
        self.report({'INFO'} if ' -> ' in message else {'WARNING'},message)
        return {'FINISHED'}

class FORMATION_OT_update(bpy.types.Operator):
    bl_idname="formation_fix.update_zip"
    bl_label="Update from ZIP"
    bl_description = "Install a trusted Toolkit ZIP and reload this add-on"
    filepath: bpy.props.StringProperty(subtype="FILE_PATH")
    filter_glob: bpy.props.StringProperty(default="*.zip", options={"HIDDEN"})

    def invoke(self, context, event):
        context.window_manager.fileselect_add(self)
        return {"RUNNING_MODAL"}

    def execute(self, context):
        from functools import partial
        from .updater import finish
        if brush.ACTIVE or (context.screen and context.screen.is_animation_playing):
            self.report({"ERROR"}, "Stop drawing and playback before updating")
            return {"CANCELLED"}
        bpy.app.timers.register(partial(finish, self.filepath), first_interval=0.1)
        return {"FINISHED"}


def engine1(p,preview,wm,drawing=None):
    TARGET,MIN_DISTANCE,EXPECTED=p.target,p.gap,0
    APPEND,KEYFRAME,CHECK_ONLY=p.append,p.keyframe,preview
    MAX_NEW,RADIUS,AS_IS=p.maximum,p.radius,p.tool=="5" and p.as_is
    CENTER,COLOR,PLANE=tuple(p.center),tuple(p.color),p.plane
    SIZE,SIDES,TURNS,SHAPE=p.size,p.sides,p.turns,p.shape
    COUNT=0 if p.tool=="2" and p.points else p.count
    UNIT,SPACING,TEXT=p.unit,p.spacing,p.text
    FILE,BACKGROUND,THRESHOLD=p.file,p.background,p.threshold
    MIN_PIXELS,USE_IMAGE_COLOR=p.pixels,p.image_color
    MODE=p.model_mode if p.tool=="5" else p.image_mode
    if drawing is not None:
        CENTER=(0,0,0)
        MIN_DISTANCE=0
        GRID=[]
        PALETTE={}
        TEXT=""
    else:
        raw=p.source.as_string() if p.source and not TEXT.strip() else p.grid
        GRID=literal_eval(raw) if raw.strip().startswith("[") else raw.strip().replace("/",chr(10)).splitlines()
        PALETTE={"R":(1,0,0),"W":(1,1,1),"B":(0,.15,1),"G":(0,1,0),"Y":(1,.65,0),"#":COLOR,"1":COLOR}
        if p.palette.strip(): PALETTE.update(literal_eval(p.palette))
    def show(lines):
        wm.formation_status=" | ".join(lines)
        print(wm.formation_status)

    def stats(points, labels):
        scene = bpy.context.scene
        p = np.asarray(points, dtype=float)
        lo, hi = p.min(axis=0), p.max(axis=0)
        lines = [f"{a}  {x:.2f} ... {y:.2f}" for a, x, y in zip("XYZ", lo, hi)]
        box=FlightBox(scene)
        lines.append(box.error or f"Outside area incl. margin: {box.outside(p)}")
        if len(p) > 1:
            threshold = MIN_DISTANCE or scene.rcsa_safety_prox_dist
            lines.append(f"Spacing setting {threshold:g} m | RCSA {scene.rcsa_safety_prox_dist:g} m")
            best = float('inf')
            close = 0
            for i in range(1, len(p)):
                diff = p[:i] - p[i]
                d2 = np.einsum("ij,ij->i", diff, diff)
                j = int(d2.argmin())
                close += int(np.count_nonzero(d2 < max(0, threshold-0.00001)**2))
                if d2[j] < best:
                    best, pair = d2[j], (labels[j], labels[i])
            dist = math.sqrt(best)
            lines += [f"Nearest  {dist:.4f} m    {pair[0]} / {pair[1]}",
                      f"Pairs below {threshold:.2f} m   {close}"]
            if close and dist > 0.00001:
                lines.append(f"Scale for spacing alone: x{math.ceil(100*threshold/dist)/100:.2f} or more")
            elif close:
                lines.append("Overlapping points: check the source.")
        return lines


    issues=[]
    def stop(message):
        if not issues:
            issues.append(str(message))

    def safe(fn):
        try:
            fn()
        except Exception as exc:
            stop(str(exc) or type(exc).__name__)
        if issues:
            show(["Stopped | Check settings",issues[0][:110]])

    def plane_point(x, y):
        if PLANE == "XZ":
            return x, 0, y
        if PLANE == "XY":
            return x, y, 0
        return stop("PLANE must be XZ or XY")


    def fit(points, size):
        p = np.asarray(points, dtype=float)
        if len(p) == 0 or size <= 0:
            return stop("Need points and positive SIZE")
        delta = p.max(axis=0) - p.min(axis=0)
        return (p - (p.min(axis=0) + delta/2)) * (size / (delta.max() or 1))


    def run(build):
        ctx = bpy.context
        if ctx.mode != 'OBJECT':
            return stop("Switch to Object Mode first")
        if 'add_planning_sphere' not in dir(bpy.ops.rcsa):
            return stop("Enable RCSA UI Design V.1.1 (EDU) in Preferences")
        from RCSA_UI_Design_V1 import rcsa_prepare_created_drone
        if RADIUS <= 0:
            return stop("RADIUS must be positive")
        scene = ctx.scene
        folders = [c for c in bpy.data.collections if c.name == 'Drones' or c.name.startswith('Drones.')]
        coll = scene.rcsa_drones_collection
        if coll is None:
            if len(folders)>1:
                return stop("Choose one RCSA Target Folder first")
            coll = folders[0] if folders else None
        if coll and (coll not in folders or coll not in list(scene.collection.children_recursive)):
            return stop("Use a Drones folder in the current scene")
        if coll and (coll.hide_viewport or coll.hide_select or coll.library):
            return stop("Enable and unlock the Drones folder")
        if coll:
            def visible(layer):
                if layer.exclude or layer.hide_viewport:
                    return False
                return layer.collection == coll or any(visible(x) for x in layer.children)
            if not visible(ctx.view_layer.layer_collection):
                return stop("Show Drones in this View Layer first")
        old = list(coll.all_objects) if coll else []
        import re
        def order(o):
            m = re.search(r"\d+",o.name)
            return (int(m.group()) if m else -1, o.name)
        old = sorted([o for o in old if getattr(getattr(o,"rcsa",None),"is_drone",False)],key=order)
        nonlocal COUNT, TARGET, APPEND
        settings = scene.formation_kit
        selected_mode = settings.selected_only and settings.tool in {"1","2","3","4","5"}
        if selected_mode:
            old, untouched = selection.partition(ctx, old)
            TARGET = len(old)
            APPEND = False
        if type(TARGET) is not int or TARGET<0:
            return stop("Check TARGET")
        preserved = old if APPEND else []
        if APPEND:
            old=[]
        goal=TARGET
        if TARGET and COUNT != 0:
            COUNT = goal
        result = build()
        if not result or issues:
            return
        coords, colors = result
        if not len(coords):
            return stop("No points. Check input.")
        p = np.asarray(coords, dtype=float) + np.asarray(CENTER, dtype=float)
        if p.shape != (len(coords), 3) or not np.isfinite(p).all():
            return stop("Invalid XYZ positions")
        if colors is None:
            colors = [COLOR]*len(p)
        rgb = np.asarray(colors, dtype=float)
        if rgb.shape != p.shape or not np.isfinite(rgb).all() or rgb.min()<0 or rgb.max()>1:
            return stop("Use RGB values between 0 and 1")
        n=len(p)
        if TARGET and n!=goal:
            return stop(f"Fixed source has {n} points. Need {goal}. Change mode or source.")
        keep = old[:n]
        extra = old[n:]
        missing = n-len(keep)
        summary = f"Reuse {len(keep)} | Add {missing} | Remove {len(extra)} | Total {n}"
        if APPEND:
            summary=f"Keep {len(preserved)} | Add {n} | Total {len(preserved)+n}"
        if MAX_NEW and missing>MAX_NEW:
            return stop("Check MAX_NEW")
        if not math.isfinite(MIN_DISTANCE) or MIN_DISTANCE<0:
            return stop("MIN_DISTANCE must be zero or positive")
        if MIN_DISTANCE and n>1:
            def nearest(q):
                best = float("inf")
                for i in range(1,len(q)):
                    diff=q[:i]-q[i]
                    best=min(best,float(np.einsum("ij,ij->i",diff,diff).min()))
                return math.sqrt(best)
            gap=nearest(p)
            if gap<=1e-10:
                return stop("Overlapping points. Adjust source first.")
            anchor=np.asarray(CENTER,dtype=float)
            if AS_IS:
                anchor=(p.min(axis=0)+p.max(axis=0))/2
            offset=p-anchor
            scale=MIN_DISTANCE/gap
            for attempt in range(5):
                p=(anchor+offset*scale).astype(np.float32).astype(float)
                actual=nearest(p)
                if actual>=MIN_DISTANCE and actual-MIN_DISTANCE<0.00005:
                    break
                if actual<=0 or not np.isfinite(actual):
                    return stop("Check distances and coordinates")
                scale*=(MIN_DISTANCE+0.000005*(attempt+1))/actual
            else:
                return stop("Cannot match spacing at these coordinates.")
        ctx.view_layer.update()
        if selected_mode and settings.selection_center and not AS_IS:
            center = np.array([tuple(o.matrix_world.translation) for o in old]).mean(0)
            p = p - p.mean(0) + center
        box=FlightBox(scene)
        if box.error: return stop(box.error)
        outside=box.outside(p) if drawing is None else 0
        if outside:
            p=box.fit_pose(p,MIN_DISTANCE)
            if p is None or box.outside(p):
                return stop("Too large for area. Adjust layout, spacing or orientation.")
            summary+=f" | Area adjusted ({outside} outside before)"
        if selected_mode:
            return selection.apply(scene, old, untouched, p, CHECK_ONLY, show)
        existing=[tuple(o.matrix_world.translation) for o in preserved]
        if CHECK_ONLY:
            return show(["Preview",summary]+stats(existing+list(p),[o.name for o in preserved]+list(range(1,n+1))))
        if existing:
            q=np.asarray(existing)
            for point in p.astype(np.float32):
                gap=float(np.linalg.norm(q-point,axis=1).min())
                if gap<max(1e-7,MIN_DISTANCE-1e-6):
                    summary += " | WARNING: groups too close"
                    break
        if any(len(o.users_collection)!=1 or len(o.users_scene)!=1 or o.library or o.parent or o.children or o.constraints for o in old):
            return stop("Shared or linked drones, parents or constraints. Check folder first.")
        frame=scene.frame_current
        if KEYFRAME and frame!=0 and old and len(old)!=n:
            return stop("Keep the same TARGET across frames. Changing object count affects every frame.")
        paths=("location","scale","color")
        def keyed_paths(obj):
            ad=obj.animation_data
            if not ad or not ad.action:
                return set()
            return {fc.data_path for layer in ad.action.layers for strip in layer.strips
                    for bag in strip.channelbags if bag.slot_handle==ad.action_slot_handle
                    for fc in bag.fcurves if len(fc.keyframe_points)}
        if KEYFRAME and frame>0:
            for obj in keep:
                animated=keyed_paths(obj)
                for path in paths:
                    if path not in animated:
                        if not obj.keyframe_insert(data_path=path,frame=0):
                            return stop("Cannot store initial pose for "+obj.name)
        if coll:
            scene.rcsa_drones_collection=coll
        made=[]
        for _ in range(missing):
            result=bpy.ops.rcsa.add_planning_sphere()
            obj=ctx.active_object
            if 'FINISHED' not in result or obj is None or not obj.rcsa.is_drone:
                return stop("Create Drone interrupted. Check the folder.")
            made.append(obj)
        drones=keep+made
        for obj,xyz,color in zip(drones,p,rgb):
            obj.location=xyz
            obj.scale=(RADIUS,)*3
            rcsa_prepare_created_drone(obj,(*map(float,color),1.0))
            if KEYFRAME:
                for path in paths:
                    if not obj.keyframe_insert(data_path=path,frame=frame):
                        return stop("Cannot key "+obj.name+" / "+path)
        for obj in extra:
            bpy.data.objects.remove(obj,do_unlink=True)
        ctx.view_layer.update()
        actual=[o for o in scene.rcsa_drones_collection.all_objects if getattr(getattr(o,"rcsa",None),"is_drone",False)]
        if set(actual)!=set(preserved+drones):
            return stop("Check folder total")
        bpy.ops.object.select_all(action='DESELECT')
        for obj in drones:
            if obj.visible_get():
                obj.select_set(True)
        if drones[-1].visible_get():
            ctx.view_layer.objects.active=drones[-1]
        show([summary]+stats([tuple(o.matrix_world.translation) for o in actual],[o.name for o in actual]))

    def spread(samples, count, keep=0):
        """เลือกจุดที่ห่างจากชุดที่เลือกไว้มากที่สุดในแต่ละรอบ"""
        p = np.asarray(samples, dtype=float)
        if not len(p) or count < 1:
            return stop("Need a non-empty source and positive COUNT")
        _, ids = np.unique(p.round(7),axis=0,return_index=True)
        ids.sort()
        if len(ids) < count:
            return stop(f"Only {len(ids)} candidate points. Lower COUNT or use a more detailed source.")
        if len(ids) == count:
            return ids
        q = p[ids]
        if np.count_nonzero(ids<keep) > count:
            keep = 0
        forced = list(np.flatnonzero(ids<keep))
        d = np.full(len(q),np.inf)
        chosen = []
        first = int(np.argmax(np.sum((q-q.mean(axis=0))**2,axis=1)))
        for i in range(count):
            idx = int(forced[i]) if i<len(forced) else (first if i==0 else int(d.argmax()))
            chosen.append(idx)
            dx = q - q[idx]
            np.minimum(d,np.einsum('ij,ij->i',dx,dx),out=d)
            d[idx] = -1
        return ids[chosen]

    # แถวละ 5 บิต อ่านจากบนลงล่าง
    FONT = {
        "A":[14,17,17,31,17,17,17], "B":[30,17,17,30,17,17,30],
        "C":[15,16,16,16,16,16,15], "D":[30,17,17,17,17,17,30],
        "E":[31,16,16,30,16,16,31], "F":[31,16,16,30,16,16,16],
        "G":[15,16,16,23,17,17,15], "H":[17,17,17,31,17,17,17],
        "I":[31,4,4,4,4,4,31], "J":[7,2,2,2,2,18,12],
        "K":[17,18,20,24,20,18,17], "L":[16,16,16,16,16,16,31],
        "M":[17,27,21,21,17,17,17], "N":[17,25,21,19,17,17,17],
        "O":[14,17,17,17,17,17,14], "P":[30,17,17,30,16,16,16],
        "Q":[14,17,17,17,21,18,13], "R":[30,17,17,30,20,18,17],
        "S":[15,16,16,14,1,1,30], "T":[31,4,4,4,4,4,4],
        "U":[17,17,17,17,17,17,14], "V":[17,17,17,17,17,10,4],
        "W":[17,17,17,21,21,21,10], "X":[17,17,10,4,10,17,17],
        "Y":[17,17,10,4,4,4,4], "Z":[31,1,2,4,8,16,31],
        "0":[14,17,19,21,25,17,14], "1":[4,12,4,4,4,4,14],
        "2":[14,17,1,2,4,8,31], "3":[30,1,1,14,1,1,30],
        "4":[2,6,10,18,31,2,2], "5":[31,16,16,30,1,1,30],
        "6":[14,16,16,30,17,17,14], "7":[31,1,2,4,8,8,8],
        "8":[14,17,17,14,17,17,14], "9":[14,17,17,15,1,1,14],
        " ":[0]*7, "-":[0,0,0,31,0,0,0], "+":[0,4,4,31,4,4,0]
    }
    def build():
        nonlocal GRID
        if TEXT.strip():
            if any(c not in FONT for c in TEXT.upper()):
                return stop("TEXT supports A-Z, 0-9, space, + and -")
            GRID = [".".join(f"{FONT[c][r]:05b}" for c in TEXT.upper()) for r in range(7)]



        if SPACING <= 0 or not GRID:
            return stop("Check GRID and SPACING")
        w, h = max(map(len, GRID)), len(GRID)
        points, colors = [], []
        for row, line in enumerate(GRID):
            for col, ch in enumerate(line):
                if ch in ". 0":
                    continue
                if ch not in PALETTE:
                    return stop(f"Add '{ch}' to PALETTE first")
                x = (col - (w-1)/2) * SPACING
                y = ((h-1)/2 - row) * SPACING
                points.append(plane_point(x, y))
                colors.append(PALETTE[ch])
        if TARGET and points and len(points)!=COUNT:
            if len(points)>COUNT:
                ids = spread(points,COUNT)
                return np.array(points)[ids], np.array(colors)[ids]
            # วางจุดย่อยภายในช่องสีเดิม แล้วเลือกให้กระจายทั่วภาพ
            n = math.ceil(math.sqrt(COUNT/len(points))) * 3
            offsets = [plane_point((i-(n-1)/2)*SPACING/n,(j-(n-1)/2)*SPACING/n)
                       for i in range(n) for j in range(n)]
            cloud = (np.array(points)[:,None,:]+np.array(offsets)).reshape(-1,3)
            samples = np.vstack([points,cloud])
            shades = np.vstack([colors,np.repeat(colors,n*n,axis=0)])
            ids = spread(samples,COUNT,keep=len(points))
            return samples[ids],shades[ids]
        return points, colors

    if drawing is not None:
        safe(lambda: run(lambda: ([r[0] for r in drawing],[r[1] for r in drawing])))
    else:
        safe(lambda: run(build))


def engine2(p,preview,wm):
    TARGET,MIN_DISTANCE,EXPECTED=p.target,p.gap,0
    APPEND,KEYFRAME,CHECK_ONLY=p.append,p.keyframe,preview
    MAX_NEW,RADIUS,AS_IS=p.maximum,p.radius,p.tool=="5" and p.as_is
    CENTER,COLOR,PLANE=tuple(p.center),tuple(p.color),p.plane
    SIZE,SIDES,TURNS,SHAPE=p.size,p.sides,p.turns,p.shape
    COUNT=0 if p.tool=="2" and p.points else p.count
    UNIT,SPACING,TEXT=p.unit,p.spacing,p.text
    FILE,BACKGROUND,THRESHOLD=p.file,p.background,p.threshold
    MIN_PIXELS,USE_IMAGE_COLOR=p.pixels,p.image_color
    MODE=p.model_mode if p.tool=="5" else p.image_mode
    PATHS=literal_eval(p.source.as_string() if p.source else p.paths)
    def show(lines):
        wm.formation_status=" | ".join(lines)
        print(wm.formation_status)

    def stats(points, labels):
        scene = bpy.context.scene
        p = np.asarray(points, dtype=float)
        lo, hi = p.min(axis=0), p.max(axis=0)
        lines = [f"{a}  {x:.2f} ... {y:.2f}" for a, x, y in zip("XYZ", lo, hi)]
        box=FlightBox(scene)
        lines.append(box.error or f"Outside area incl. margin: {box.outside(p)}")
        if len(p) > 1:
            threshold = MIN_DISTANCE or scene.rcsa_safety_prox_dist
            lines.append(f"Spacing setting {threshold:g} m | RCSA {scene.rcsa_safety_prox_dist:g} m")
            best = float('inf')
            close = 0
            for i in range(1, len(p)):
                diff = p[:i] - p[i]
                d2 = np.einsum("ij,ij->i", diff, diff)
                j = int(d2.argmin())
                close += int(np.count_nonzero(d2 < max(0, threshold-0.00001)**2))
                if d2[j] < best:
                    best, pair = d2[j], (labels[j], labels[i])
            dist = math.sqrt(best)
            lines += [f"Nearest  {dist:.4f} m    {pair[0]} / {pair[1]}",
                      f"Pairs below {threshold:.2f} m   {close}"]
            if close and dist > 0.00001:
                lines.append(f"Scale for spacing alone: x{math.ceil(100*threshold/dist)/100:.2f} or more")
            elif close:
                lines.append("Overlapping points: check the source.")
        return lines


    issues=[]
    def stop(message):
        if not issues:
            issues.append(str(message))

    def safe(fn):
        try:
            fn()
        except Exception as exc:
            stop(str(exc) or type(exc).__name__)
        if issues:
            show(["Stopped | Check settings",issues[0][:110]])

    def plane_point(x, y):
        if PLANE == "XZ":
            return x, 0, y
        if PLANE == "XY":
            return x, y, 0
        return stop("PLANE must be XZ or XY")


    def fit(points, size):
        p = np.asarray(points, dtype=float)
        if len(p) == 0 or size <= 0:
            return stop("Need points and positive SIZE")
        delta = p.max(axis=0) - p.min(axis=0)
        return (p - (p.min(axis=0) + delta/2)) * (size / (delta.max() or 1))


    def run(build):
        ctx = bpy.context
        if ctx.mode != 'OBJECT':
            return stop("Switch to Object Mode first")
        if 'add_planning_sphere' not in dir(bpy.ops.rcsa):
            return stop("Enable RCSA UI Design V.1.1 (EDU) in Preferences")
        from RCSA_UI_Design_V1 import rcsa_prepare_created_drone
        if RADIUS <= 0:
            return stop("RADIUS must be positive")
        scene = ctx.scene
        folders = [c for c in bpy.data.collections if c.name == 'Drones' or c.name.startswith('Drones.')]
        coll = scene.rcsa_drones_collection
        if coll is None:
            if len(folders)>1:
                return stop("Choose one RCSA Target Folder first")
            coll = folders[0] if folders else None
        if coll and (coll not in folders or coll not in list(scene.collection.children_recursive)):
            return stop("Use a Drones folder in the current scene")
        if coll and (coll.hide_viewport or coll.hide_select or coll.library):
            return stop("Enable and unlock the Drones folder")
        if coll:
            def visible(layer):
                if layer.exclude or layer.hide_viewport:
                    return False
                return layer.collection == coll or any(visible(x) for x in layer.children)
            if not visible(ctx.view_layer.layer_collection):
                return stop("Show Drones in this View Layer first")
        old = list(coll.all_objects) if coll else []
        import re
        def order(o):
            m = re.search(r"\d+",o.name)
            return (int(m.group()) if m else -1, o.name)
        old = sorted([o for o in old if getattr(getattr(o,"rcsa",None),"is_drone",False)],key=order)
        nonlocal COUNT, TARGET, APPEND
        settings = scene.formation_kit
        selected_mode = settings.selected_only and settings.tool in {"1","2","3","4","5"}
        if selected_mode:
            old, untouched = selection.partition(ctx, old)
            TARGET = len(old)
            APPEND = False
        if type(TARGET) is not int or TARGET<0:
            return stop("Check TARGET")
        preserved = old if APPEND else []
        if APPEND:
            old=[]
        goal=TARGET
        if TARGET and COUNT != 0:
            COUNT = goal
        result = build()
        if not result or issues:
            return
        coords, colors = result
        if not len(coords):
            return stop("No points. Check input.")
        p = np.asarray(coords, dtype=float) + np.asarray(CENTER, dtype=float)
        if p.shape != (len(coords), 3) or not np.isfinite(p).all():
            return stop("Invalid XYZ positions")
        if colors is None:
            colors = [COLOR]*len(p)
        rgb = np.asarray(colors, dtype=float)
        if rgb.shape != p.shape or not np.isfinite(rgb).all() or rgb.min()<0 or rgb.max()>1:
            return stop("Use RGB values between 0 and 1")
        n=len(p)
        if TARGET and n!=goal:
            return stop(f"Fixed source has {n} points. Need {goal}. Change mode or source.")
        keep = old[:n]
        extra = old[n:]
        missing = n-len(keep)
        summary = f"Reuse {len(keep)} | Add {missing} | Remove {len(extra)} | Total {n}"
        if APPEND:
            summary=f"Keep {len(preserved)} | Add {n} | Total {len(preserved)+n}"
        if MAX_NEW and missing>MAX_NEW:
            return stop("Check MAX_NEW")
        if not math.isfinite(MIN_DISTANCE) or MIN_DISTANCE<0:
            return stop("MIN_DISTANCE must be zero or positive")
        if MIN_DISTANCE and n>1:
            def nearest(q):
                best = float("inf")
                for i in range(1,len(q)):
                    diff=q[:i]-q[i]
                    best=min(best,float(np.einsum("ij,ij->i",diff,diff).min()))
                return math.sqrt(best)
            gap=nearest(p)
            if gap<=1e-10:
                return stop("Overlapping points. Adjust source first.")
            anchor=np.asarray(CENTER,dtype=float)
            if AS_IS:
                anchor=(p.min(axis=0)+p.max(axis=0))/2
            offset=p-anchor
            scale=MIN_DISTANCE/gap
            for attempt in range(5):
                p=(anchor+offset*scale).astype(np.float32).astype(float)
                actual=nearest(p)
                if actual>=MIN_DISTANCE and actual-MIN_DISTANCE<0.00005:
                    break
                if actual<=0 or not np.isfinite(actual):
                    return stop("Check distances and coordinates")
                scale*=(MIN_DISTANCE+0.000005*(attempt+1))/actual
            else:
                return stop("Cannot match spacing at these coordinates.")
        ctx.view_layer.update()
        if selected_mode and settings.selection_center and not AS_IS:
            center = np.array([tuple(o.matrix_world.translation) for o in old]).mean(0)
            p = p - p.mean(0) + center
        box=FlightBox(scene)
        if box.error: return stop(box.error)
        outside=box.outside(p)
        if outside:
            p=box.fit_pose(p,MIN_DISTANCE)
            if p is None or box.outside(p):
                return stop("Too large for area. Adjust layout, spacing or orientation.")
            summary+=f" | Area adjusted ({outside} outside before)"
        if selected_mode:
            return selection.apply(scene, old, untouched, p, CHECK_ONLY, show)
        existing=[tuple(o.matrix_world.translation) for o in preserved]
        if CHECK_ONLY:
            return show(["Preview",summary]+stats(existing+list(p),[o.name for o in preserved]+list(range(1,n+1))))
        if existing:
            q=np.asarray(existing)
            for point in p.astype(np.float32):
                gap=float(np.linalg.norm(q-point,axis=1).min())
                if gap<max(1e-7,MIN_DISTANCE-1e-6):
                    summary += " | WARNING: groups too close"
                    break
        if any(len(o.users_collection)!=1 or len(o.users_scene)!=1 or o.library or o.parent or o.children or o.constraints for o in old):
            return stop("Shared or linked drones, parents or constraints. Check folder first.")
        frame=scene.frame_current
        if KEYFRAME and frame!=0 and old and len(old)!=n:
            return stop("Keep the same TARGET across frames. Changing object count affects every frame.")
        paths=("location","scale","color")
        def keyed_paths(obj):
            ad=obj.animation_data
            if not ad or not ad.action:
                return set()
            return {fc.data_path for layer in ad.action.layers for strip in layer.strips
                    for bag in strip.channelbags if bag.slot_handle==ad.action_slot_handle
                    for fc in bag.fcurves if len(fc.keyframe_points)}
        if KEYFRAME and frame>0:
            for obj in keep:
                animated=keyed_paths(obj)
                for path in paths:
                    if path not in animated:
                        if not obj.keyframe_insert(data_path=path,frame=0):
                            return stop("Cannot store initial pose for "+obj.name)
        if coll:
            scene.rcsa_drones_collection=coll
        made=[]
        for _ in range(missing):
            result=bpy.ops.rcsa.add_planning_sphere()
            obj=ctx.active_object
            if 'FINISHED' not in result or obj is None or not obj.rcsa.is_drone:
                return stop("Create Drone interrupted. Check the folder.")
            made.append(obj)
        drones=keep+made
        for obj,xyz,color in zip(drones,p,rgb):
            obj.location=xyz
            obj.scale=(RADIUS,)*3
            rcsa_prepare_created_drone(obj,(*map(float,color),1.0))
            if KEYFRAME:
                for path in paths:
                    if not obj.keyframe_insert(data_path=path,frame=frame):
                        return stop("Cannot key "+obj.name+" / "+path)
        for obj in extra:
            bpy.data.objects.remove(obj,do_unlink=True)
        ctx.view_layer.update()
        actual=[o for o in scene.rcsa_drones_collection.all_objects if getattr(getattr(o,"rcsa",None),"is_drone",False)]
        if set(actual)!=set(preserved+drones):
            return stop("Check folder total")
        bpy.ops.object.select_all(action='DESELECT')
        for obj in drones:
            if obj.visible_get():
                obj.select_set(True)
        if drones[-1].visible_get():
            ctx.view_layer.objects.active=drones[-1]
        show([summary]+stats([tuple(o.matrix_world.translation) for o in actual],[o.name for o in actual]))

    def distribute(paths, count):
        """เก็บทุกมุม ใช้จุดร่วมครั้งเดียว แล้วแบ่งด้านที่มีช่วงห่างมากที่สุดก่อน"""
        import heapq
        vertices = {}
        segments = {}
        for path in paths:
            prev = None
            for raw in path:
                point = tuple(round(float(x), 8) for x in raw)
                if len(point) != 3:
                    return stop("Use triples for XYZ")
                vertices[point] = None
                if prev is not None and prev != point:
                    segments[tuple(sorted((prev,point)))] = None
                prev = point
        if count == 0:
            return list(vertices)
        if count < len(vertices) or not segments:
            return stop(f"Need COUNT >= {len(vertices)} and a line, or COUNT = 0")
        edges = list(segments)
        lengths = [math.dist(a,b) for a,b in edges]
        heap = [(-d, i) for i,d in enumerate(lengths)]
        heapq.heapify(heap)
        splits = [1]*len(edges)
        for _ in range(count-len(vertices)):
            _,i = heapq.heappop(heap)
            splits[i] += 1
            heapq.heappush(heap, (-lengths[i]/splits[i], i))
        points = list(vertices)
        for (a,b),n in zip(edges, splits):
            for k in range(1,n):
                points.append(tuple(x+(y-x)*k/n for x,y in zip(a,b)))
        if len({tuple(round(x,7) for x in p) for p in points}) < len(points):
            return stop("Lines overlap. Split each line at the shared intersection or remove duplicate segments.")
        return points

    def build():
        if UNIT <= 0:
            return stop("UNIT must be positive")
        paths = [[plane_point(*p) if len(p)==2 else p for p in line] for line in PATHS]
        return np.array(distribute(paths, COUNT)) * UNIT, None

    safe(lambda: run(build))


def engine3(p,preview,wm):
    TARGET,MIN_DISTANCE,EXPECTED=p.target,p.gap,0
    APPEND,KEYFRAME,CHECK_ONLY=p.append,p.keyframe,preview
    MAX_NEW,RADIUS,AS_IS=p.maximum,p.radius,p.tool=="5" and p.as_is
    CENTER,COLOR,PLANE=tuple(p.center),tuple(p.color),p.plane
    SIZE,SIDES,TURNS,SHAPE=p.size,p.sides,p.turns,p.shape
    COUNT=0 if p.tool=="2" and p.points else p.count
    UNIT,SPACING,TEXT=p.unit,p.spacing,p.text
    FILE,BACKGROUND,THRESHOLD=p.file,p.background,p.threshold
    MIN_PIXELS,USE_IMAGE_COLOR=p.pixels,p.image_color
    MODE=p.model_mode if p.tool=="5" else p.image_mode
    def show(lines):
        wm.formation_status=" | ".join(lines)
        print(wm.formation_status)

    def stats(points, labels):
        scene = bpy.context.scene
        p = np.asarray(points, dtype=float)
        lo, hi = p.min(axis=0), p.max(axis=0)
        lines = [f"{a}  {x:.2f} ... {y:.2f}" for a, x, y in zip("XYZ", lo, hi)]
        box=FlightBox(scene)
        lines.append(box.error or f"Outside area incl. margin: {box.outside(p)}")
        if len(p) > 1:
            threshold = MIN_DISTANCE or scene.rcsa_safety_prox_dist
            lines.append(f"Spacing setting {threshold:g} m | RCSA {scene.rcsa_safety_prox_dist:g} m")
            best = float('inf')
            close = 0
            for i in range(1, len(p)):
                diff = p[:i] - p[i]
                d2 = np.einsum("ij,ij->i", diff, diff)
                j = int(d2.argmin())
                close += int(np.count_nonzero(d2 < max(0, threshold-0.00001)**2))
                if d2[j] < best:
                    best, pair = d2[j], (labels[j], labels[i])
            dist = math.sqrt(best)
            lines += [f"Nearest  {dist:.4f} m    {pair[0]} / {pair[1]}",
                      f"Pairs below {threshold:.2f} m   {close}"]
            if close and dist > 0.00001:
                lines.append(f"Scale for spacing alone: x{math.ceil(100*threshold/dist)/100:.2f} or more")
            elif close:
                lines.append("Overlapping points: check the source.")
        return lines


    issues=[]
    def stop(message):
        if not issues:
            issues.append(str(message))

    def safe(fn):
        try:
            fn()
        except Exception as exc:
            stop(str(exc) or type(exc).__name__)
        if issues:
            show(["Stopped | Check settings",issues[0][:110]])

    def plane_point(x, y):
        if PLANE == "XZ":
            return x, 0, y
        if PLANE == "XY":
            return x, y, 0
        return stop("PLANE must be XZ or XY")


    def fit(points, size):
        p = np.asarray(points, dtype=float)
        if len(p) == 0 or size <= 0:
            return stop("Need points and positive SIZE")
        delta = p.max(axis=0) - p.min(axis=0)
        return (p - (p.min(axis=0) + delta/2)) * (size / (delta.max() or 1))


    def run(build):
        ctx = bpy.context
        if ctx.mode != 'OBJECT':
            return stop("Switch to Object Mode first")
        if 'add_planning_sphere' not in dir(bpy.ops.rcsa):
            return stop("Enable RCSA UI Design V.1.1 (EDU) in Preferences")
        from RCSA_UI_Design_V1 import rcsa_prepare_created_drone
        if RADIUS <= 0:
            return stop("RADIUS must be positive")
        scene = ctx.scene
        folders = [c for c in bpy.data.collections if c.name == 'Drones' or c.name.startswith('Drones.')]
        coll = scene.rcsa_drones_collection
        if coll is None:
            if len(folders)>1:
                return stop("Choose one RCSA Target Folder first")
            coll = folders[0] if folders else None
        if coll and (coll not in folders or coll not in list(scene.collection.children_recursive)):
            return stop("Use a Drones folder in the current scene")
        if coll and (coll.hide_viewport or coll.hide_select or coll.library):
            return stop("Enable and unlock the Drones folder")
        if coll:
            def visible(layer):
                if layer.exclude or layer.hide_viewport:
                    return False
                return layer.collection == coll or any(visible(x) for x in layer.children)
            if not visible(ctx.view_layer.layer_collection):
                return stop("Show Drones in this View Layer first")
        old = list(coll.all_objects) if coll else []
        import re
        def order(o):
            m = re.search(r"\d+",o.name)
            return (int(m.group()) if m else -1, o.name)
        old = sorted([o for o in old if getattr(getattr(o,"rcsa",None),"is_drone",False)],key=order)
        nonlocal COUNT, TARGET, APPEND
        settings = scene.formation_kit
        selected_mode = settings.selected_only and settings.tool in {"1","2","3","4","5"}
        if selected_mode:
            old, untouched = selection.partition(ctx, old)
            TARGET = len(old)
            APPEND = False
        if type(TARGET) is not int or TARGET<0:
            return stop("Check TARGET")
        preserved = old if APPEND else []
        if APPEND:
            old=[]
        goal=TARGET
        if TARGET and COUNT != 0:
            COUNT = goal
        result = build()
        if not result or issues:
            return
        coords, colors = result
        if not len(coords):
            return stop("No points. Check input.")
        p = np.asarray(coords, dtype=float) + np.asarray(CENTER, dtype=float)
        if p.shape != (len(coords), 3) or not np.isfinite(p).all():
            return stop("Invalid XYZ positions")
        if colors is None:
            colors = [COLOR]*len(p)
        rgb = np.asarray(colors, dtype=float)
        if rgb.shape != p.shape or not np.isfinite(rgb).all() or rgb.min()<0 or rgb.max()>1:
            return stop("Use RGB values between 0 and 1")
        n=len(p)
        if TARGET and n!=goal:
            return stop(f"Fixed source has {n} points. Need {goal}. Change mode or source.")
        keep = old[:n]
        extra = old[n:]
        missing = n-len(keep)
        summary = f"Reuse {len(keep)} | Add {missing} | Remove {len(extra)} | Total {n}"
        if APPEND:
            summary=f"Keep {len(preserved)} | Add {n} | Total {len(preserved)+n}"
        if MAX_NEW and missing>MAX_NEW:
            return stop("Check MAX_NEW")
        if not math.isfinite(MIN_DISTANCE) or MIN_DISTANCE<0:
            return stop("MIN_DISTANCE must be zero or positive")
        if MIN_DISTANCE and n>1:
            def nearest(q):
                best = float("inf")
                for i in range(1,len(q)):
                    diff=q[:i]-q[i]
                    best=min(best,float(np.einsum("ij,ij->i",diff,diff).min()))
                return math.sqrt(best)
            gap=nearest(p)
            if gap<=1e-10:
                return stop("Overlapping points. Adjust source first.")
            anchor=np.asarray(CENTER,dtype=float)
            if AS_IS:
                anchor=(p.min(axis=0)+p.max(axis=0))/2
            offset=p-anchor
            scale=MIN_DISTANCE/gap
            for attempt in range(5):
                p=(anchor+offset*scale).astype(np.float32).astype(float)
                actual=nearest(p)
                if actual>=MIN_DISTANCE and actual-MIN_DISTANCE<0.00005:
                    break
                if actual<=0 or not np.isfinite(actual):
                    return stop("Check distances and coordinates")
                scale*=(MIN_DISTANCE+0.000005*(attempt+1))/actual
            else:
                return stop("Cannot match spacing at these coordinates.")
        ctx.view_layer.update()
        if selected_mode and settings.selection_center and not AS_IS:
            center = np.array([tuple(o.matrix_world.translation) for o in old]).mean(0)
            p = p - p.mean(0) + center
        box=FlightBox(scene)
        if box.error: return stop(box.error)
        outside=box.outside(p)
        if outside:
            p=box.fit_pose(p,MIN_DISTANCE)
            if p is None or box.outside(p):
                return stop("Too large for area. Adjust layout, spacing or orientation.")
            summary+=f" | Area adjusted ({outside} outside before)"
        if selected_mode:
            return selection.apply(scene, old, untouched, p, CHECK_ONLY, show)
        existing=[tuple(o.matrix_world.translation) for o in preserved]
        if CHECK_ONLY:
            return show(["Preview",summary]+stats(existing+list(p),[o.name for o in preserved]+list(range(1,n+1))))
        if existing:
            q=np.asarray(existing)
            for point in p.astype(np.float32):
                gap=float(np.linalg.norm(q-point,axis=1).min())
                if gap<max(1e-7,MIN_DISTANCE-1e-6):
                    summary += " | WARNING: groups too close"
                    break
        if any(len(o.users_collection)!=1 or len(o.users_scene)!=1 or o.library or o.parent or o.children or o.constraints for o in old):
            return stop("Shared or linked drones, parents or constraints. Check folder first.")
        frame=scene.frame_current
        if KEYFRAME and frame!=0 and old and len(old)!=n:
            return stop("Keep the same TARGET across frames. Changing object count affects every frame.")
        paths=("location","scale","color")
        def keyed_paths(obj):
            ad=obj.animation_data
            if not ad or not ad.action:
                return set()
            return {fc.data_path for layer in ad.action.layers for strip in layer.strips
                    for bag in strip.channelbags if bag.slot_handle==ad.action_slot_handle
                    for fc in bag.fcurves if len(fc.keyframe_points)}
        if KEYFRAME and frame>0:
            for obj in keep:
                animated=keyed_paths(obj)
                for path in paths:
                    if path not in animated:
                        if not obj.keyframe_insert(data_path=path,frame=0):
                            return stop("Cannot store initial pose for "+obj.name)
        if coll:
            scene.rcsa_drones_collection=coll
        made=[]
        for _ in range(missing):
            result=bpy.ops.rcsa.add_planning_sphere()
            obj=ctx.active_object
            if 'FINISHED' not in result or obj is None or not obj.rcsa.is_drone:
                return stop("Create Drone interrupted. Check the folder.")
            made.append(obj)
        drones=keep+made
        for obj,xyz,color in zip(drones,p,rgb):
            obj.location=xyz
            obj.scale=(RADIUS,)*3
            rcsa_prepare_created_drone(obj,(*map(float,color),1.0))
            if KEYFRAME:
                for path in paths:
                    if not obj.keyframe_insert(data_path=path,frame=frame):
                        return stop("Cannot key "+obj.name+" / "+path)
        for obj in extra:
            bpy.data.objects.remove(obj,do_unlink=True)
        ctx.view_layer.update()
        actual=[o for o in scene.rcsa_drones_collection.all_objects if getattr(getattr(o,"rcsa",None),"is_drone",False)]
        if set(actual)!=set(preserved+drones):
            return stop("Check folder total")
        bpy.ops.object.select_all(action='DESELECT')
        for obj in drones:
            if obj.visible_get():
                obj.select_set(True)
        if drones[-1].visible_get():
            ctx.view_layer.objects.active=drones[-1]
        show([summary]+stats([tuple(o.matrix_world.translation) for o in actual],[o.name for o in actual]))

    def spread(samples, count, keep=0):
        """เลือกจุดที่ห่างจากชุดที่เลือกไว้มากที่สุดในแต่ละรอบ"""
        p = np.asarray(samples, dtype=float)
        if not len(p) or count < 1:
            return stop("Need a non-empty source and positive COUNT")
        _, ids = np.unique(p.round(7),axis=0,return_index=True)
        ids.sort()
        if len(ids) < count:
            return stop(f"Only {len(ids)} candidate points. Lower COUNT or use a more detailed source.")
        if len(ids) == count:
            return ids
        q = p[ids]
        if np.count_nonzero(ids<keep) > count:
            keep = 0
        forced = list(np.flatnonzero(ids<keep))
        d = np.full(len(q),np.inf)
        chosen = []
        first = int(np.argmax(np.sum((q-q.mean(axis=0))**2,axis=1)))
        for i in range(count):
            idx = int(forced[i]) if i<len(forced) else (first if i==0 else int(d.argmax()))
            chosen.append(idx)
            dx = q - q[idx]
            np.minimum(d,np.einsum('ij,ij->i',dx,dx),out=d)
            d[idx] = -1
        return ids[chosen]

    def load_pixels():
        import os
        if FILE:
            path = bpy.path.abspath(FILE)
            if not os.path.isfile(path):
                return stop(f"File not found: {path}")
            image = bpy.data.images.load(path, check_existing=False)
        else:
            obj = bpy.context.active_object
            if not obj or not obj.select_get() or obj.type != 'EMPTY' or obj.empty_display_type != 'IMAGE':
                return stop("Set FILE or select an Image Reference in Object Mode")
            image = obj.data
        try:
            w,h = image.size
            if not w or not h or image.channels != 4:
                return stop("Use an RGB/RGBA PNG or JPG")
            pixels = np.empty(w*h*4, dtype=np.float32)
            image.pixels.foreach_get(pixels)
            srgb = not image.is_float and image.colorspace_settings.name == "sRGB"
            return pixels.reshape(h,w,4),srgb
        finally:
            if FILE:
                bpy.data.images.remove(image)


    def components(mask,rgb,clean=False):
        # จัดกลุ่มพิกเซลที่แตะกันทั้ง 8 ทิศ แล้วหาจุดศูนย์กลางแต่ละกลุ่ม
        parent = []
        runs = []
        def root(i):
            while parent[i] != i:
                parent[i] = parent[parent[i]]
                i = parent[i]
            return i
        prev = []
        for y,row in enumerate(mask):
            changes = np.flatnonzero(np.diff(np.r_[False,row,False]))
            curr = []
            j = 0
            if len(runs)>300000:
                return stop("Noisy image. Crop or simplify the background first.")
            for left,right in changes.reshape(-1,2):
                a,b = int(left),int(right)
                idx = len(parent)
                parent.append(idx)
                runs.append((y,a,b))
                curr.append((a,b,idx))
                while j<len(prev) and prev[j][1]<a:
                    j += 1
                for k in range(j,len(prev)):
                    x1,x2,old = prev[k]
                    if x1>b:
                        break
                    parent[root(old)] = root(idx)
            prev = curr
        groups = {}
        for i,(y,a,b) in enumerate(runs):
            s = groups.setdefault(root(i),np.zeros(6))
            n = b-a
            s[0] += n
            s[1] += n*(a+b-1)/2
            s[2] += n*y
            s[3:] += rgb[y,a:b].sum(axis=0)
        if clean:
            for i,(y,a,b) in enumerate(runs):
                if groups[root(i)][0] < MIN_PIXELS:
                    mask[y,a:b] = False
            return
        dots = [s[1:]/s[0] for s in groups.values() if s[0]>=MIN_PIXELS]
        if not dots:
            return stop("No separate dots. Check MIN_PIXELS or BACKGROUND.")
        dots = np.asarray(sorted(dots,key=lambda d:(-d[1],d[0])))
        return dots[:,:2],dots[:,2:]


    def build():
        rgba,srgb = load_pixels()
        rgb = rgba[:,:,:3]
        alpha = rgba[:,:,3]
        if not 0 <= THRESHOLD < 1:
            return stop("THRESHOLD must be >= 0 and < 1")
        if BACKGROUND == "WHITE":
            mask = (1-rgb.min(axis=2))*alpha > THRESHOLD
        elif BACKGROUND == "BLACK":
            mask = rgb.max(axis=2)*alpha > THRESHOLD
        elif BACKGROUND == "ALPHA":
            mask = alpha > THRESHOLD
        else:
            return stop("Choose WHITE, BLACK or ALPHA")
        if not mask.any():
            return stop("No foreground. Check BACKGROUND and THRESHOLD")
        if mask.all():
            return stop("Entire image selected. Check background or use a transparent PNG.")
        if MODE=="DOTS":
            xy,colors = components(mask,rgb)
        elif MODE in {"EDGE","FILL"}:
            if MIN_PIXELS>1:
                components(mask,rgb,clean=True)
            if not mask.any():
                return stop("No groups. Reduce MIN_PIXELS.")
            if MODE=="EDGE":
                m = np.pad(mask,1)
                mask = mask & ~(m[1:-1,:-2] & m[1:-1,2:] & m[:-2,1:-1] & m[2:,1:-1])
            y,x = np.nonzero(mask)
            if len(x)>max(60000,COUNT*8):
                rng = np.random.default_rng(42)
                ids = rng.choice(len(x),max(60000,COUNT*8),replace=False)
                x,y = x[ids],y[ids]
            xy = np.column_stack((x,y))
            ids = spread(xy,COUNT)
            xy,colors = xy[ids],rgb[y[ids],x[ids]]
        else:
            return stop("Choose EDGE, FILL or DOTS")
        if srgb:
            colors = np.where(colors<=0.04045,colors/12.92,((colors+0.055)/1.055)**2.4)
        # Blender จัดพิกเซลจากล่างขึ้นบนอยู่แล้ว จึงไม่ต้องกลับภาพอีกครั้ง
        pts = [plane_point(*p) for p in fit(xy,SIZE)]
        return pts, np.clip(colors,0,1) if USE_IMAGE_COLOR else None

    safe(lambda: run(build))


def engine4(p,preview,wm):
    TARGET,MIN_DISTANCE,EXPECTED=p.target,p.gap,0
    APPEND,KEYFRAME,CHECK_ONLY=p.append,p.keyframe,preview
    MAX_NEW,RADIUS,AS_IS=p.maximum,p.radius,p.tool=="5" and p.as_is
    CENTER,COLOR,PLANE=tuple(p.center),tuple(p.color),p.plane
    SIZE,SIDES,TURNS,SHAPE=p.size,p.sides,p.turns,p.shape
    COUNT=0 if p.tool=="2" and p.points else p.count
    UNIT,SPACING,TEXT=p.unit,p.spacing,p.text
    FILE,BACKGROUND,THRESHOLD=p.file,p.background,p.threshold
    MIN_PIXELS,USE_IMAGE_COLOR=p.pixels,p.image_color
    MODE=p.model_mode if p.tool=="5" else p.image_mode
    def show(lines):
        wm.formation_status=" | ".join(lines)
        print(wm.formation_status)

    def stats(points, labels):
        scene = bpy.context.scene
        p = np.asarray(points, dtype=float)
        lo, hi = p.min(axis=0), p.max(axis=0)
        lines = [f"{a}  {x:.2f} ... {y:.2f}" for a, x, y in zip("XYZ", lo, hi)]
        box=FlightBox(scene)
        lines.append(box.error or f"Outside area incl. margin: {box.outside(p)}")
        if len(p) > 1:
            threshold = MIN_DISTANCE or scene.rcsa_safety_prox_dist
            lines.append(f"Spacing setting {threshold:g} m | RCSA {scene.rcsa_safety_prox_dist:g} m")
            best = float('inf')
            close = 0
            for i in range(1, len(p)):
                diff = p[:i] - p[i]
                d2 = np.einsum("ij,ij->i", diff, diff)
                j = int(d2.argmin())
                close += int(np.count_nonzero(d2 < max(0, threshold-0.00001)**2))
                if d2[j] < best:
                    best, pair = d2[j], (labels[j], labels[i])
            dist = math.sqrt(best)
            lines += [f"Nearest  {dist:.4f} m    {pair[0]} / {pair[1]}",
                      f"Pairs below {threshold:.2f} m   {close}"]
            if close and dist > 0.00001:
                lines.append(f"Scale for spacing alone: x{math.ceil(100*threshold/dist)/100:.2f} or more")
            elif close:
                lines.append("Overlapping points: check the source.")
        return lines


    issues=[]
    def stop(message):
        if not issues:
            issues.append(str(message))

    def safe(fn):
        try:
            fn()
        except Exception as exc:
            stop(str(exc) or type(exc).__name__)
        if issues:
            show(["Stopped | Check settings",issues[0][:110]])

    def plane_point(x, y):
        if PLANE == "XZ":
            return x, 0, y
        if PLANE == "XY":
            return x, y, 0
        return stop("PLANE must be XZ or XY")


    def fit(points, size):
        p = np.asarray(points, dtype=float)
        if len(p) == 0 or size <= 0:
            return stop("Need points and positive SIZE")
        delta = p.max(axis=0) - p.min(axis=0)
        return (p - (p.min(axis=0) + delta/2)) * (size / (delta.max() or 1))


    def run(build):
        ctx = bpy.context
        if ctx.mode != 'OBJECT':
            return stop("Switch to Object Mode first")
        if 'add_planning_sphere' not in dir(bpy.ops.rcsa):
            return stop("Enable RCSA UI Design V.1.1 (EDU) in Preferences")
        from RCSA_UI_Design_V1 import rcsa_prepare_created_drone
        if RADIUS <= 0:
            return stop("RADIUS must be positive")
        scene = ctx.scene
        folders = [c for c in bpy.data.collections if c.name == 'Drones' or c.name.startswith('Drones.')]
        coll = scene.rcsa_drones_collection
        if coll is None:
            if len(folders)>1:
                return stop("Choose one RCSA Target Folder first")
            coll = folders[0] if folders else None
        if coll and (coll not in folders or coll not in list(scene.collection.children_recursive)):
            return stop("Use a Drones folder in the current scene")
        if coll and (coll.hide_viewport or coll.hide_select or coll.library):
            return stop("Enable and unlock the Drones folder")
        if coll:
            def visible(layer):
                if layer.exclude or layer.hide_viewport:
                    return False
                return layer.collection == coll or any(visible(x) for x in layer.children)
            if not visible(ctx.view_layer.layer_collection):
                return stop("Show Drones in this View Layer first")
        old = list(coll.all_objects) if coll else []
        import re
        def order(o):
            m = re.search(r"\d+",o.name)
            return (int(m.group()) if m else -1, o.name)
        old = sorted([o for o in old if getattr(getattr(o,"rcsa",None),"is_drone",False)],key=order)
        nonlocal COUNT, TARGET, APPEND
        settings = scene.formation_kit
        selected_mode = settings.selected_only and settings.tool in {"1","2","3","4","5"}
        if selected_mode:
            old, untouched = selection.partition(ctx, old)
            TARGET = len(old)
            APPEND = False
        if type(TARGET) is not int or TARGET<0:
            return stop("Check TARGET")
        preserved = old if APPEND else []
        if APPEND:
            old=[]
        goal=TARGET
        if TARGET and COUNT != 0:
            COUNT = goal
        result = build()
        if not result or issues:
            return
        coords, colors = result
        if not len(coords):
            return stop("No points. Check input.")
        p = np.asarray(coords, dtype=float) + np.asarray(CENTER, dtype=float)
        if p.shape != (len(coords), 3) or not np.isfinite(p).all():
            return stop("Invalid XYZ positions")
        if colors is None:
            colors = [COLOR]*len(p)
        rgb = np.asarray(colors, dtype=float)
        if rgb.shape != p.shape or not np.isfinite(rgb).all() or rgb.min()<0 or rgb.max()>1:
            return stop("Use RGB values between 0 and 1")
        n=len(p)
        if TARGET and n!=goal:
            return stop(f"Fixed source has {n} points. Need {goal}. Change mode or source.")
        keep = old[:n]
        extra = old[n:]
        missing = n-len(keep)
        summary = f"Reuse {len(keep)} | Add {missing} | Remove {len(extra)} | Total {n}"
        if APPEND:
            summary=f"Keep {len(preserved)} | Add {n} | Total {len(preserved)+n}"
        if MAX_NEW and missing>MAX_NEW:
            return stop("Check MAX_NEW")
        if not math.isfinite(MIN_DISTANCE) or MIN_DISTANCE<0:
            return stop("MIN_DISTANCE must be zero or positive")
        if MIN_DISTANCE and n>1:
            def nearest(q):
                best = float("inf")
                for i in range(1,len(q)):
                    diff=q[:i]-q[i]
                    best=min(best,float(np.einsum("ij,ij->i",diff,diff).min()))
                return math.sqrt(best)
            gap=nearest(p)
            if gap<=1e-10:
                return stop("Overlapping points. Adjust source first.")
            anchor=np.asarray(CENTER,dtype=float)
            if AS_IS:
                anchor=(p.min(axis=0)+p.max(axis=0))/2
            offset=p-anchor
            scale=MIN_DISTANCE/gap
            for attempt in range(5):
                p=(anchor+offset*scale).astype(np.float32).astype(float)
                actual=nearest(p)
                if actual>=MIN_DISTANCE and actual-MIN_DISTANCE<0.00005:
                    break
                if actual<=0 or not np.isfinite(actual):
                    return stop("Check distances and coordinates")
                scale*=(MIN_DISTANCE+0.000005*(attempt+1))/actual
            else:
                return stop("Cannot match spacing at these coordinates.")
        ctx.view_layer.update()
        if selected_mode and settings.selection_center and not AS_IS:
            center = np.array([tuple(o.matrix_world.translation) for o in old]).mean(0)
            p = p - p.mean(0) + center
        box=FlightBox(scene)
        if box.error: return stop(box.error)
        outside=box.outside(p)
        if outside:
            p=box.fit_pose(p,MIN_DISTANCE)
            if p is None or box.outside(p):
                return stop("Too large for area. Adjust layout, spacing or orientation.")
            summary+=f" | Area adjusted ({outside} outside before)"
        if selected_mode:
            return selection.apply(scene, old, untouched, p, CHECK_ONLY, show)
        existing=[tuple(o.matrix_world.translation) for o in preserved]
        if CHECK_ONLY:
            return show(["Preview",summary]+stats(existing+list(p),[o.name for o in preserved]+list(range(1,n+1))))
        if existing:
            q=np.asarray(existing)
            for point in p.astype(np.float32):
                gap=float(np.linalg.norm(q-point,axis=1).min())
                if gap<max(1e-7,MIN_DISTANCE-1e-6):
                    summary += " | WARNING: groups too close"
                    break
        if any(len(o.users_collection)!=1 or len(o.users_scene)!=1 or o.library or o.parent or o.children or o.constraints for o in old):
            return stop("Shared or linked drones, parents or constraints. Check folder first.")
        frame=scene.frame_current
        if KEYFRAME and frame!=0 and old and len(old)!=n:
            return stop("Keep the same TARGET across frames. Changing object count affects every frame.")
        paths=("location","scale","color")
        def keyed_paths(obj):
            ad=obj.animation_data
            if not ad or not ad.action:
                return set()
            return {fc.data_path for layer in ad.action.layers for strip in layer.strips
                    for bag in strip.channelbags if bag.slot_handle==ad.action_slot_handle
                    for fc in bag.fcurves if len(fc.keyframe_points)}
        if KEYFRAME and frame>0:
            for obj in keep:
                animated=keyed_paths(obj)
                for path in paths:
                    if path not in animated:
                        if not obj.keyframe_insert(data_path=path,frame=0):
                            return stop("Cannot store initial pose for "+obj.name)
        if coll:
            scene.rcsa_drones_collection=coll
        made=[]
        for _ in range(missing):
            result=bpy.ops.rcsa.add_planning_sphere()
            obj=ctx.active_object
            if 'FINISHED' not in result or obj is None or not obj.rcsa.is_drone:
                return stop("Create Drone interrupted. Check the folder.")
            made.append(obj)
        drones=keep+made
        for obj,xyz,color in zip(drones,p,rgb):
            obj.location=xyz
            obj.scale=(RADIUS,)*3
            rcsa_prepare_created_drone(obj,(*map(float,color),1.0))
            if KEYFRAME:
                for path in paths:
                    if not obj.keyframe_insert(data_path=path,frame=frame):
                        return stop("Cannot key "+obj.name+" / "+path)
        for obj in extra:
            bpy.data.objects.remove(obj,do_unlink=True)
        ctx.view_layer.update()
        actual=[o for o in scene.rcsa_drones_collection.all_objects if getattr(getattr(o,"rcsa",None),"is_drone",False)]
        if set(actual)!=set(preserved+drones):
            return stop("Check folder total")
        bpy.ops.object.select_all(action='DESELECT')
        for obj in drones:
            if obj.visible_get():
                obj.select_set(True)
        if drones[-1].visible_get():
            ctx.view_layer.objects.active=drones[-1]
        show([summary]+stats([tuple(o.matrix_world.translation) for o in actual],[o.name for o in actual]))

    def distribute(paths, count):
        """เก็บทุกมุม ใช้จุดร่วมครั้งเดียว แล้วแบ่งด้านที่มีช่วงห่างมากที่สุดก่อน"""
        import heapq
        vertices = {}
        segments = {}
        for path in paths:
            prev = None
            for raw in path:
                point = tuple(round(float(x), 8) for x in raw)
                if len(point) != 3:
                    return stop("Use triples for XYZ")
                vertices[point] = None
                if prev is not None and prev != point:
                    segments[tuple(sorted((prev,point)))] = None
                prev = point
        if count == 0:
            return list(vertices)
        if count < len(vertices) or not segments:
            return stop(f"Need COUNT >= {len(vertices)} and a line, or COUNT = 0")
        edges = list(segments)
        lengths = [math.dist(a,b) for a,b in edges]
        heap = [(-d, i) for i,d in enumerate(lengths)]
        heapq.heapify(heap)
        splits = [1]*len(edges)
        for _ in range(count-len(vertices)):
            _,i = heapq.heappop(heap)
            splits[i] += 1
            heapq.heappush(heap, (-lengths[i]/splits[i], i))
        points = list(vertices)
        for (a,b),n in zip(edges, splits):
            for k in range(1,n):
                points.append(tuple(x+(y-x)*k/n for x,y in zip(a,b)))
        if len({tuple(round(x,7) for x in p) for p in points}) < len(points):
            return stop("Lines overlap. Split each line at the shared intersection or remove duplicate segments.")
        return points

    def along(points,n,closed):
        p = np.asarray(points, dtype=float)
        if closed:
            p = np.vstack([p,p[0]])
        lengths = np.linalg.norm(np.diff(p,axis=0),axis=1)
        s = np.r_[0, np.cumsum(lengths)]
        targets = np.linspace(0,s[-1],n,endpoint=not closed)
        return np.column_stack([np.interp(targets,s,axis) for axis in p.T])

    def build():
        from math import sin, cos, pi, sqrt, tau
        shape = SHAPE.strip().upper()
        if COUNT < 3 or SIDES < 3 or TURNS <= 0:
            return stop("Use COUNT and SIDES >= 3, TURNS > 0")
        def ring(i,n,r=1):
            a = pi/2 + tau*i/n
            return plane_point(r*cos(a), r*sin(a))
        if shape == "CIRCLE":
            pts = [ring(i,COUNT) for i in range(COUNT)]
        elif shape in {"TRIANGLE","SQUARE","STAR","POLYGON"}:
            if shape == "SQUARE":
                v = [plane_point(x,y) for x,y in [(-1,-1),(1,-1),(1,1),(-1,1)]]
            elif shape == "STAR":
                v = [ring(i,2*SIDES,0.45 if i%2 else 1) for i in range(2*SIDES)]
            else:
                n = 3 if shape=="TRIANGLE" else SIDES
                v = [ring(i,n) for i in range(n)]
            pts = distribute([v+[v[0]]],COUNT)
        elif shape == "HEART":
            # เส้นครึ่งขวาจากรอยหยักผ่านปีกโค้งถึงปลายหัวใจ แล้วสะท้อนข้ามแกน
            half = [plane_point(1+math.sqrt(2)*cos(t),math.sqrt(2)*sin(t))
                    for t in np.linspace(3*pi/4,-pi/4,1500)]
            half.append(plane_point(0,-3))
            v = half + [(-x,y,z) for x,y,z in half[-2:0:-1]]
            pts = along(v,COUNT,True)
        elif shape in {"CUBE","PYRAMID"}:
            base = [(-1,-1,-1),(1,-1,-1),(1,1,-1),(-1,1,-1)]
            paths = [base+[base[0]]]
            if shape=="CUBE":
                top = [(x,y,1) for x,y,z in base]
                paths.append(top+[top[0]])
            else:
                top = [(0,0,1)]*4
            pts = distribute(paths+[[a,b] for a,b in zip(base,top)],COUNT)
        elif shape in {"SPHERE","CYLINDER","CONE"}:
            pts = []
            for i in range(COUNT):
                f = (i+0.5)/COUNT
                a = i*pi*(3-sqrt(5))
                z = 1-2*f
                r = 1
                if shape=="SPHERE":
                    r = sqrt(1-z*z)
                if shape=="CONE":
                    r = sqrt(f)
                    z = 1-2*r
                pts.append((r*cos(a),r*sin(a),z))
        elif shape in {"HELIX","SPIRAL"}:
            v = []
            for t in np.linspace(0,1,4000):
                a = tau*TURNS*t
                if shape=="HELIX":
                    v.append((cos(a),sin(a),2*t-1))
                else:
                    v.append(plane_point(t*cos(a),t*sin(a)))
            pts = along(v,COUNT,False)
        else:
            return stop("Unknown SHAPE. See list at top.")
        return fit(pts,SIZE), None

    safe(lambda: run(build))


def engine5(p,preview,wm):
    TARGET,MIN_DISTANCE,EXPECTED=p.target,p.gap,0
    APPEND,KEYFRAME,CHECK_ONLY=p.append,p.keyframe,preview
    MAX_NEW,RADIUS,AS_IS=p.maximum,p.radius,p.tool=="5" and p.as_is
    CENTER,COLOR,PLANE=tuple(p.center),tuple(p.color),p.plane
    SIZE,SIDES,TURNS,SHAPE=p.size,p.sides,p.turns,p.shape
    COUNT=0 if p.tool=="2" and p.points else p.count
    UNIT,SPACING,TEXT=p.unit,p.spacing,p.text
    FILE,BACKGROUND,THRESHOLD=p.file,p.background,p.threshold
    MIN_PIXELS,USE_IMAGE_COLOR=p.pixels,p.image_color
    MODE=p.model_mode if p.tool=="5" else p.image_mode
    def show(lines):
        wm.formation_status=" | ".join(lines)
        print(wm.formation_status)

    def stats(points, labels):
        scene = bpy.context.scene
        p = np.asarray(points, dtype=float)
        lo, hi = p.min(axis=0), p.max(axis=0)
        lines = [f"{a}  {x:.2f} ... {y:.2f}" for a, x, y in zip("XYZ", lo, hi)]
        box=FlightBox(scene)
        lines.append(box.error or f"Outside area incl. margin: {box.outside(p)}")
        if len(p) > 1:
            threshold = MIN_DISTANCE or scene.rcsa_safety_prox_dist
            lines.append(f"Spacing setting {threshold:g} m | RCSA {scene.rcsa_safety_prox_dist:g} m")
            best = float('inf')
            close = 0
            for i in range(1, len(p)):
                diff = p[:i] - p[i]
                d2 = np.einsum("ij,ij->i", diff, diff)
                j = int(d2.argmin())
                close += int(np.count_nonzero(d2 < max(0, threshold-0.00001)**2))
                if d2[j] < best:
                    best, pair = d2[j], (labels[j], labels[i])
            dist = math.sqrt(best)
            lines += [f"Nearest  {dist:.4f} m    {pair[0]} / {pair[1]}",
                      f"Pairs below {threshold:.2f} m   {close}"]
            if close and dist > 0.00001:
                lines.append(f"Scale for spacing alone: x{math.ceil(100*threshold/dist)/100:.2f} or more")
            elif close:
                lines.append("Overlapping points: check the source.")
        return lines


    issues=[]
    def stop(message):
        if not issues:
            issues.append(str(message))

    def safe(fn):
        try:
            fn()
        except Exception as exc:
            stop(str(exc) or type(exc).__name__)
        if issues:
            show(["Stopped | Check settings",issues[0][:110]])

    def plane_point(x, y):
        if PLANE == "XZ":
            return x, 0, y
        if PLANE == "XY":
            return x, y, 0
        return stop("PLANE must be XZ or XY")


    def fit(points, size):
        p = np.asarray(points, dtype=float)
        if len(p) == 0 or size <= 0:
            return stop("Need points and positive SIZE")
        delta = p.max(axis=0) - p.min(axis=0)
        return (p - (p.min(axis=0) + delta/2)) * (size / (delta.max() or 1))


    def run(build):
        ctx = bpy.context
        if ctx.mode != 'OBJECT':
            return stop("Switch to Object Mode first")
        if 'add_planning_sphere' not in dir(bpy.ops.rcsa):
            return stop("Enable RCSA UI Design V.1.1 (EDU) in Preferences")
        from RCSA_UI_Design_V1 import rcsa_prepare_created_drone
        if RADIUS <= 0:
            return stop("RADIUS must be positive")
        scene = ctx.scene
        folders = [c for c in bpy.data.collections if c.name == 'Drones' or c.name.startswith('Drones.')]
        coll = scene.rcsa_drones_collection
        if coll is None:
            if len(folders)>1:
                return stop("Choose one RCSA Target Folder first")
            coll = folders[0] if folders else None
        if coll and (coll not in folders or coll not in list(scene.collection.children_recursive)):
            return stop("Use a Drones folder in the current scene")
        if coll and (coll.hide_viewport or coll.hide_select or coll.library):
            return stop("Enable and unlock the Drones folder")
        if coll:
            def visible(layer):
                if layer.exclude or layer.hide_viewport:
                    return False
                return layer.collection == coll or any(visible(x) for x in layer.children)
            if not visible(ctx.view_layer.layer_collection):
                return stop("Show Drones in this View Layer first")
        old = list(coll.all_objects) if coll else []
        import re
        def order(o):
            m = re.search(r"\d+",o.name)
            return (int(m.group()) if m else -1, o.name)
        old = sorted([o for o in old if getattr(getattr(o,"rcsa",None),"is_drone",False)],key=order)
        nonlocal COUNT, TARGET, APPEND
        settings = scene.formation_kit
        selected_mode = settings.selected_only and settings.tool in {"1","2","3","4","5"}
        if selected_mode:
            old, untouched = selection.partition(ctx, old)
            TARGET = len(old)
            APPEND = False
        if type(TARGET) is not int or TARGET<0:
            return stop("Check TARGET")
        preserved = old if APPEND else []
        if APPEND:
            old=[]
        goal=TARGET
        if TARGET and COUNT != 0:
            COUNT = goal
        result = build()
        if not result or issues:
            return
        coords, colors = result
        if not len(coords):
            return stop("No points. Check input.")
        p = np.asarray(coords, dtype=float) + np.asarray(CENTER, dtype=float)
        if p.shape != (len(coords), 3) or not np.isfinite(p).all():
            return stop("Invalid XYZ positions")
        if colors is None:
            colors = [COLOR]*len(p)
        rgb = np.asarray(colors, dtype=float)
        if rgb.shape != p.shape or not np.isfinite(rgb).all() or rgb.min()<0 or rgb.max()>1:
            return stop("Use RGB values between 0 and 1")
        n=len(p)
        if TARGET and n!=goal:
            return stop(f"Fixed source has {n} points. Need {goal}. Change mode or source.")
        keep = old[:n]
        extra = old[n:]
        missing = n-len(keep)
        summary = f"Reuse {len(keep)} | Add {missing} | Remove {len(extra)} | Total {n}"
        if APPEND:
            summary=f"Keep {len(preserved)} | Add {n} | Total {len(preserved)+n}"
        if MAX_NEW and missing>MAX_NEW:
            return stop("Check MAX_NEW")
        if not math.isfinite(MIN_DISTANCE) or MIN_DISTANCE<0:
            return stop("MIN_DISTANCE must be zero or positive")
        if MIN_DISTANCE and n>1:
            def nearest(q):
                best = float("inf")
                for i in range(1,len(q)):
                    diff=q[:i]-q[i]
                    best=min(best,float(np.einsum("ij,ij->i",diff,diff).min()))
                return math.sqrt(best)
            gap=nearest(p)
            if gap<=1e-10:
                return stop("Overlapping points. Adjust source first.")
            anchor=np.asarray(CENTER,dtype=float)
            if AS_IS:
                anchor=(p.min(axis=0)+p.max(axis=0))/2
            offset=p-anchor
            scale=MIN_DISTANCE/gap
            for attempt in range(5):
                p=(anchor+offset*scale).astype(np.float32).astype(float)
                actual=nearest(p)
                if actual>=MIN_DISTANCE and actual-MIN_DISTANCE<0.00005:
                    break
                if actual<=0 or not np.isfinite(actual):
                    return stop("Check distances and coordinates")
                scale*=(MIN_DISTANCE+0.000005*(attempt+1))/actual
            else:
                return stop("Cannot match spacing at these coordinates.")
        ctx.view_layer.update()
        if selected_mode and settings.selection_center and not AS_IS:
            center = np.array([tuple(o.matrix_world.translation) for o in old]).mean(0)
            p = p - p.mean(0) + center
        box=FlightBox(scene)
        if box.error: return stop(box.error)
        outside=box.outside(p)
        if outside:
            p=box.fit_pose(p,MIN_DISTANCE)
            if p is None or box.outside(p):
                return stop("Too large for area. Adjust layout, spacing or orientation.")
            summary+=f" | Area adjusted ({outside} outside before)"
        if selected_mode:
            return selection.apply(scene, old, untouched, p, CHECK_ONLY, show)
        existing=[tuple(o.matrix_world.translation) for o in preserved]
        if CHECK_ONLY:
            return show(["Preview",summary]+stats(existing+list(p),[o.name for o in preserved]+list(range(1,n+1))))
        if existing:
            q=np.asarray(existing)
            for point in p.astype(np.float32):
                gap=float(np.linalg.norm(q-point,axis=1).min())
                if gap<max(1e-7,MIN_DISTANCE-1e-6):
                    summary += " | WARNING: groups too close"
                    break
        if any(len(o.users_collection)!=1 or len(o.users_scene)!=1 or o.library or o.parent or o.children or o.constraints for o in old):
            return stop("Shared or linked drones, parents or constraints. Check folder first.")
        frame=scene.frame_current
        if KEYFRAME and frame!=0 and old and len(old)!=n:
            return stop("Keep the same TARGET across frames. Changing object count affects every frame.")
        paths=("location","scale","color")
        def keyed_paths(obj):
            ad=obj.animation_data
            if not ad or not ad.action:
                return set()
            return {fc.data_path for layer in ad.action.layers for strip in layer.strips
                    for bag in strip.channelbags if bag.slot_handle==ad.action_slot_handle
                    for fc in bag.fcurves if len(fc.keyframe_points)}
        if KEYFRAME and frame>0:
            for obj in keep:
                animated=keyed_paths(obj)
                for path in paths:
                    if path not in animated:
                        if not obj.keyframe_insert(data_path=path,frame=0):
                            return stop("Cannot store initial pose for "+obj.name)
        if coll:
            scene.rcsa_drones_collection=coll
        made=[]
        for _ in range(missing):
            result=bpy.ops.rcsa.add_planning_sphere()
            obj=ctx.active_object
            if 'FINISHED' not in result or obj is None or not obj.rcsa.is_drone:
                return stop("Create Drone interrupted. Check the folder.")
            made.append(obj)
        drones=keep+made
        for obj,xyz,color in zip(drones,p,rgb):
            obj.location=xyz
            obj.scale=(RADIUS,)*3
            rcsa_prepare_created_drone(obj,(*map(float,color),1.0))
            if KEYFRAME:
                for path in paths:
                    if not obj.keyframe_insert(data_path=path,frame=frame):
                        return stop("Cannot key "+obj.name+" / "+path)
        for obj in extra:
            bpy.data.objects.remove(obj,do_unlink=True)
        ctx.view_layer.update()
        actual=[o for o in scene.rcsa_drones_collection.all_objects if getattr(getattr(o,"rcsa",None),"is_drone",False)]
        if set(actual)!=set(preserved+drones):
            return stop("Check folder total")
        bpy.ops.object.select_all(action='DESELECT')
        for obj in drones:
            if obj.visible_get():
                obj.select_set(True)
        if drones[-1].visible_get():
            ctx.view_layer.objects.active=drones[-1]
        show([summary]+stats([tuple(o.matrix_world.translation) for o in actual],[o.name for o in actual]))

    def spread(samples, count, keep=0):
        """เลือกจุดที่ห่างจากชุดที่เลือกไว้มากที่สุดในแต่ละรอบ"""
        p = np.asarray(samples, dtype=float)
        if not len(p) or count < 1:
            return stop("Need a non-empty source and positive COUNT")
        _, ids = np.unique(p.round(7),axis=0,return_index=True)
        ids.sort()
        if len(ids) < count:
            return stop(f"Only {len(ids)} candidate points. Lower COUNT or use a more detailed source.")
        if len(ids) == count:
            return ids
        q = p[ids]
        if np.count_nonzero(ids<keep) > count:
            keep = 0
        forced = list(np.flatnonzero(ids<keep))
        d = np.full(len(q),np.inf)
        chosen = []
        first = int(np.argmax(np.sum((q-q.mean(axis=0))**2,axis=1)))
        for i in range(count):
            idx = int(forced[i]) if i<len(forced) else (first if i==0 else int(d.argmax()))
            chosen.append(idx)
            dx = q - q[idx]
            np.minimum(d,np.einsum('ij,ij->i',dx,dx),out=d)
            d[idx] = -1
        return ids[chosen]

    def distribute(paths, count):
        """เก็บทุกมุม ใช้จุดร่วมครั้งเดียว แล้วแบ่งด้านที่มีช่วงห่างมากที่สุดก่อน"""
        import heapq
        vertices = {}
        segments = {}
        for path in paths:
            prev = None
            for raw in path:
                point = tuple(round(float(x), 8) for x in raw)
                if len(point) != 3:
                    return stop("Use triples for XYZ")
                vertices[point] = None
                if prev is not None and prev != point:
                    segments[tuple(sorted((prev,point)))] = None
                prev = point
        if count == 0:
            return list(vertices)
        if count < len(vertices) or not segments:
            return stop(f"Need COUNT >= {len(vertices)} and a line, or COUNT = 0")
        edges = list(segments)
        lengths = [math.dist(a,b) for a,b in edges]
        heap = [(-d, i) for i,d in enumerate(lengths)]
        heapq.heapify(heap)
        splits = [1]*len(edges)
        for _ in range(count-len(vertices)):
            _,i = heapq.heappop(heap)
            splits[i] += 1
            heapq.heappush(heap, (-lengths[i]/splits[i], i))
        points = list(vertices)
        for (a,b),n in zip(edges, splits):
            for k in range(1,n):
                points.append(tuple(x+(y-x)*k/n for x,y in zip(a,b)))
        if len({tuple(round(x,7) for x in p) for p in points}) < len(points):
            return stop("Lines overlap. Split each line at the shared intersection or remove duplicate segments.")
        return points

    def build():
        obj = bpy.context.active_object
        if (not obj or not obj.select_get() or obj.type not in {"MESH","CURVE","FONT","SURFACE"}
                or getattr(getattr(obj,"rcsa",None),"is_drone",False)):
            return stop("Select one source Mesh, Curve or Text outside Drones")
        if COUNT < 1 and MODE!="VERTS":
            return stop("COUNT must be positive")
        ref = obj.evaluated_get(bpy.context.evaluated_depsgraph_get())
        mesh = ref.to_mesh()
        try:
            p = np.array([tuple(ref.matrix_world @ v.co) for v in mesh.vertices])
            if not len(p):
                return stop("Empty model")
            if MODE=="VERTS":
                _,indices = np.unique(p.round(7),axis=0,return_index=True)
                pts = p[np.sort(indices)]
            elif MODE in {"EDGES","BORDER"}:
                edges = np.array([tuple(e.vertices) for e in mesh.edges],dtype=int)
                if MODE=="BORDER":
                    uses = np.bincount([loop.edge_index for loop in mesh.loops],minlength=len(edges))
                    edges = edges[uses<2]
                if not len(edges):
                    return stop("No edges in this mode. For a closed mesh try EDGES or SURFACE.")
                a,b = p[edges[:,0]],p[edges[:,1]]
                lengths = np.linalg.norm(b-a,axis=1)
                if not lengths.sum():
                    return stop("Zero-length edges")
                corners = p[np.unique(edges)]
                if len(corners)<=COUNT and len(edges)<=COUNT*2:
                    try:
                        pts = np.asarray(distribute(list(zip(a,b)),COUNT))
                        return (pts if AS_IS else fit(pts,SIZE)),None
                    except ValueError:
                        pass
                ends = lengths.cumsum()
                d = np.linspace(0,ends[-1],max(3000,COUNT*80),endpoint=False)
                ix = np.searchsorted(ends,d,side='right').clip(max=len(edges)-1)
                t = (1-(ends[ix]-d)/np.maximum(lengths[ix],1e-12))[:,None]
                samples = np.vstack([corners,a[ix]+t*(b[ix]-a[ix])])
                pts = samples[spread(samples,COUNT,keep=len(corners))]
            elif MODE=="SURFACE":
                mesh.calc_loop_triangles()
                faces = np.array([tuple(t.vertices) for t in mesh.loop_triangles],dtype=int)
                if not len(faces):
                    return stop("No surface. Use EDGES for open lines.")
                a,b,c = (p[faces[:,k]] for k in range(3))
                area = np.linalg.norm(np.cross(b-a,c-a),axis=1)
                if not area.sum():
                    return stop("No triangle with positive area")
                rng = np.random.default_rng(12)
                ix = rng.choice(len(area),max(6000,COUNT*80),p=area/area.sum())
                u = np.sqrt(rng.random((len(ix),1)))
                v = rng.random((len(ix),1))
                samples = (1-u)*a[ix] + u*((1-v)*b[ix]+v*c[ix])
                pts = samples[spread(samples,COUNT)]
            else:
                return stop("Choose VERTS, EDGES, BORDER or SURFACE")
            return (pts if AS_IS else fit(pts,SIZE)),None
        finally:
            ref.to_mesh_clear()

    if AS_IS:
        CENTER = (0,0,0)
    safe(lambda: run(build))


def engine6(p,preview,wm):
    TARGET,MIN_DISTANCE,EXPECTED=p.target,p.gap,0
    APPEND,KEYFRAME,CHECK_ONLY=p.append,p.keyframe,preview
    MAX_NEW,RADIUS,AS_IS=p.maximum,p.radius,p.tool=="5" and p.as_is
    CENTER,COLOR,PLANE=tuple(p.center),tuple(p.color),p.plane
    SIZE,SIDES,TURNS,SHAPE=p.size,p.sides,p.turns,p.shape
    COUNT=0 if p.tool=="2" and p.points else p.count
    UNIT,SPACING,TEXT=p.unit,p.spacing,p.text
    FILE,BACKGROUND,THRESHOLD=p.file,p.background,p.threshold
    MIN_PIXELS,USE_IMAGE_COLOR=p.pixels,p.image_color
    MODE=p.model_mode if p.tool=="5" else p.image_mode
    def show(lines):
        wm.formation_status=" | ".join(lines)
        print(wm.formation_status)

    def stats(points, labels):
        scene = bpy.context.scene
        p = np.asarray(points, dtype=float)
        lo, hi = p.min(axis=0), p.max(axis=0)
        lines = [f"{a}  {x:.2f} ... {y:.2f}" for a, x, y in zip("XYZ", lo, hi)]
        box=FlightBox(scene)
        lines.append(box.error or f"Outside area incl. margin: {box.outside(p)}")
        if len(p) > 1:
            threshold = MIN_DISTANCE or scene.rcsa_safety_prox_dist
            lines.append(f"Spacing setting {threshold:g} m | RCSA {scene.rcsa_safety_prox_dist:g} m")
            best = float('inf')
            close = 0
            for i in range(1, len(p)):
                diff = p[:i] - p[i]
                d2 = np.einsum("ij,ij->i", diff, diff)
                j = int(d2.argmin())
                close += int(np.count_nonzero(d2 < max(0, threshold-0.00001)**2))
                if d2[j] < best:
                    best, pair = d2[j], (labels[j], labels[i])
            dist = math.sqrt(best)
            lines += [f"Nearest  {dist:.4f} m    {pair[0]} / {pair[1]}",
                      f"Pairs below {threshold:.2f} m   {close}"]
            if close and dist > 0.00001:
                lines.append(f"Scale for spacing alone: x{math.ceil(100*threshold/dist)/100:.2f} or more")
            elif close:
                lines.append("Overlapping points: check the source.")
        return lines


    issues=[]
    def stop(message):
        if not issues:
            issues.append(str(message))

    def safe(fn):
        try:
            fn()
        except Exception as exc:
            stop(str(exc) or type(exc).__name__)
        if issues:
            show(["Stopped | Check settings",issues[0][:110]])

    def check():
        nonlocal EXPECTED

        scene = bpy.context.scene
        if not hasattr(scene, "rcsa_drones_collection"):
            return stop("Enable RCSA UI Design V.1.1 (EDU)")
        coll = scene.rcsa_drones_collection or bpy.data.collections.get('Drones')
        if coll is None or coll not in list(scene.collection.children_recursive) or not coll.all_objects:
            return stop("No objects in the RCSA Target Folder of this scene")
        objects = list(coll.all_objects)
        drones = [o for o in objects if getattr(getattr(o, "rcsa", None), "is_drone", False)]
        lines = [f"{coll.name} | Frame {scene.frame_current} | RCSA drones: {len(drones)}"]
        EXPECTED = TARGET or EXPECTED
        if EXPECTED:
            lines.append(f"Expected {EXPECTED}   " + ("OK" if len(drones)==EXPECTED else "COUNT MISMATCH"))
        lines.append(f"Other objects: {len(objects)-len(drones)} | Stats include all objects in folder")
        bpy.context.view_layer.update()
        show(lines+stats([tuple(o.matrix_world.translation) for o in objects], [o.name for o in objects]))


    safe(check)

engines={"1":engine1,"2":engine2,"3":engine3,"4":engine4,"5":engine5,"6":engine6}
from bpy.props import BoolProperty, EnumProperty, IntProperty, FloatProperty, StringProperty, FloatVectorProperty, PointerProperty
from ast import literal_eval

def choices(names,default):
    return EnumProperty(items=[(n,n.title(),"") for n in names.split()],default=default)

class FORMATION_Settings(bpy.types.PropertyGroup):
    margin: FloatProperty(default=0.35,min=0,description="ระยะเผื่อขอบกระบอกจากจุดกลางโดรนทุกด้าน")
    tool: EnumProperty(items=[(str(i),f"{i:02}   {name}","") for i,name in enumerate(["Grid & Text","Lines / XYZ","Image","Shapes","Model","Check","Fix Timeline","Drone Brush"],1)],default="4")
    target: IntProperty(default=300,min=0)
    fix_selected: BoolProperty(name="Selected Drones Only", default=False,
        description="แก้เฉพาะโดรนที่เลือก ใช้ลำอื่นใน Target Folder เป็นสิ่งกีดขวาง")
    fix_keep_frames: BoolProperty(name="Keep Original Frames", default=True,
        description="คงเฟรมต้นและปลาย เพิ่มจุดหลบเฉพาะภายในช่วง ไม่เลื่อนคีย์ถัดไปหรือคีย์ไฟ")
    selected_only: BoolProperty(name="Selected Drones", default=False,
        description="จัดรูปทรงเฉพาะโดรนที่เลือก คีย์ตำแหน่งที่เฟรมปัจจุบัน คงสีและขนาดเดิม")
    selection_center: BoolProperty(name="Use selection center", default=True,
        description="ใช้ตำแหน่งเฉลี่ยของกลุ่มที่เลือกเป็นจุดกลาง")
    append: BoolProperty(default=False)
    gap: FloatProperty(default=2,min=0,precision=3,description="ระยะคู่ใกล้สุด 0 เพื่อคงขนาดหรือพิกัด")
    center: FloatVectorProperty(size=3,default=(0,0,25),subtype='XYZ')
    color: FloatVectorProperty(size=3,default=(1,1,1),min=0,max=1,subtype='COLOR')
    radius: FloatProperty(default=.35,min=.001)
    keyframe: BoolProperty(default=True)
    maximum: IntProperty(default=1000,min=0)
    plane: choices("XZ XY","XZ")
    text: StringProperty()
    grid: StringProperty(default=".RR...RR./RRRR.RRRR/RRRRRRRRR/.WWWWWWW./..BBBBB../...BBB.../....B....")
    source: PointerProperty(type=bpy.types.Text,description="อ่านข้อมูลจาก Text Block เท่านั้น ไม่รันโค้ด")
    palette: StringProperty(description="Optional dictionary of RGB values")
    spacing: FloatProperty(default=2.5,min=.001)
    paths: StringProperty(default="[[(-6,0),(-3,7),(0,14),(3,7),(6,0)],[(-3,7),(3,7)]]")
    unit: FloatProperty(default=2.5,min=.001)
    points: BoolProperty(default=False)
    file: StringProperty(subtype="FILE_PATH")
    image_mode: choices("EDGE FILL DOTS","EDGE")
    background: choices("WHITE BLACK ALPHA","WHITE")
    threshold: FloatProperty(default=.2,min=0,max=.999)
    pixels: IntProperty(default=4,min=1)
    image_color: BoolProperty(default=False)
    size: FloatProperty(default=30,min=.001)
    shape: choices("CUBE PYRAMID SPHERE HELIX CYLINDER CONE CIRCLE HEART STAR POLYGON TRIANGLE SQUARE SPIRAL","CUBE")
    sides: IntProperty(default=5,min=3)
    turns: IntProperty(default=3,min=1)
    model_mode: choices("EDGES VERTS BORDER SURFACE","EDGES")
    as_is: BoolProperty(default=False)
    count: IntProperty(default=80,min=1)
    advanced: BoolProperty(default=False)

class FORMATION_OT_make(bpy.types.Operator):
    bl_idname="formation_fix.make"
    bl_label="Formation"
    bl_options={'UNDO'}
    preview: BoolProperty(default=True)

    def invoke(self,context,event):
        p=context.scene.formation_kit
        c=getattr(context.scene,"rcsa_drones_collection",None) or bpy.data.collections.get("Drones")
        if not self.preview and not p.selected_only and p.tool not in {"6","7"} and not p.append and c and (not p.target or len(c.all_objects)>p.target):
            return context.window_manager.invoke_confirm(self,event,title="Replace formation?",message="Excess drones may be deleted across all frames.")
        return self.execute(context)

    def execute(self,context):
        p=context.scene.formation_kit
        wm=context.window_manager
        wm.formation_status=""
        try:
            if p.tool in engines:
                engines[p.tool](p, self.preview,wm)
        except Exception as exc:
            wm.formation_status="Stopped | "+str(exc)
        if "WARNING: endpoint spacing" in wm.formation_status:
            self.report({'WARNING'}, "Selected drones are too close at this frame. Check spacing and center.")
        if wm.formation_status.startswith("Stopped"):
            self.report({'WARNING'},wm.formation_status[:180])
        return {'FINISHED'}

def draw_tools(layout,p,context):
    t=p.tool
    prop=lambda key,title:layout.prop(p,key,text=title)
    selected = t != "6" and p.selected_only
    if t != "6":
        layout.prop(p,"selected_only",toggle=True)
    if selected:
        count = len(selection.drones(context))
        layout.label(text=f"{count} selected  |  Location keys only")
        if not (t=="5" and p.as_is):
            layout.prop(p,"selection_center")
        layout.label(text="Keeps size and color", icon="INFO")
        layout.label(text="Preview checks this frame only")
    else:
        prop("target","Add count" if p.append and t!="6" else "Target")
    prop("gap","Min distance (m)")
    if t!="6":
        if not selected:
            row=layout.row(align=True)
            row.prop(p,"append",text="Append",toggle=True)
            row.prop(p,"keyframe",text="Keyframe",toggle=True)
            if p.append: layout.label(text="Adds a new group each run",icon="INFO")
        if t=="1":
            prop("text","Text")
            if not p.text.strip():
                prop("grid","Grid")
                layout.label(text="/ = next row   . = empty")
                prop("source","Grid text")
                prop("palette","Palette")
            prop("spacing","Spacing")
        elif t=="2":
            prop("paths","Paths")
            prop("source","Paths text")
            prop("points","Points only")
            prop("unit","Unit")
        elif t=="3":
            prop("file","File")
            if not p.file: layout.label(text="Select an Image Empty")
            prop("image_mode","Image")
            prop("background","Background")
            prop("threshold","Threshold")
            prop("pixels","Min pixels")
            if not selected: prop("image_color","Use image colors")
        elif t=="4":
            prop("shape","Shape")
            if p.shape in {"STAR","POLYGON"}: prop("sides","Sides")
            if p.shape in {"HELIX","SPIRAL"}: prop("turns","Turns")
        elif t=="5":
            layout.label(text="Select a source outside Drones")
            prop("model_mode","Model")
            prop("as_is","World coordinates")
            if p.as_is and p.gap: layout.label(text="Set distance 0 for exact XYZ",icon='INFO')
        if not selected and not p.target and t!="1": prop("count","Sample count")
        if t!="5": prop("plane","2D plane")
        if not (t=="5" and p.as_is):
            if t in {"3","4","5"}: prop("size","Size")
            if not selected or not p.selection_center: prop("center","Offset" if t=="2" else "Center")
        if p.gap: layout.label(text="Distance overrides size",icon="INFO")
        if not selected:
            if t!="3" or not p.image_color: prop("color","Color")
            prop("advanced","Advanced")
            if p.advanced:
                prop("radius","Radius")
                prop("maximum","Max new")
    row=layout.column(align=True)
    row.enabled=context.mode=="OBJECT" and not (context.screen and context.screen.is_animation_playing) and (not selected or count>0)
    row.scale_y=1.25
    row.operator("formation_fix.make",text="Check Drones" if t=="6" else "Preview",icon='VIEWZOOM').preview=True
    if t!="6":
        row.operator("formation_fix.make",text="Key Selected Drones" if selected else "Append Group" if p.append else "Apply Formation",icon="PLAY").preview=False

class FORMATION_OT_game(bpy.types.Operator):
    bl_idname = "formation_fix.preview_game"
    bl_label = "Preview in Game"
    bl_description = "Open the current scene animation in GroundView"

    def execute(self, context):
        import subprocess
        import tempfile
        from pathlib import Path
        from .groundview import export_show

        import os
        bundled = Path(__file__).resolve().parent / "GroundView.exe"
        exe = Path(os.environ.get("GROUNDVIEW_EXE") or bundled)
        if not exe.is_file() and bundled.is_file():
            exe = bundled
        if not exe.is_file():
            self.report({'ERROR'}, f"GroundView not found at {exe}")
            return {'CANCELLED'}
        try:
            folder = tempfile.TemporaryDirectory(prefix="GroundView-")
            path = Path(folder.name) / "preview.json"
            export_show(context.scene, path)
            player = subprocess.Popen([str(exe), "--", "--preview", str(path)], cwd=exe.parent)
            def cleanup():
                if player.poll() is None:
                    return 5.0
                folder.cleanup()
                return None
            bpy.app.timers.register(cleanup, first_interval=5.0, persistent=True)
        except Exception as exc:
            self.report({'ERROR'}, str(exc))
            return {'CANCELLED'}
        return {'FINISHED'}


class FORMATION_PT_main(bpy.types.Panel):
    bl_idname="FORMATION_PT_main"
    bl_label="Formation Toolkit  3.7"
    bl_space_type='VIEW_3D'
    bl_region_type='UI'
    bl_category='Formation'
    def draw(self,context):
        layout=self.layout
        s=context.scene
        wm=context.window_manager
        c=getattr(s,'rcsa_drones_collection',None)
        p=s.formation_kit
        preview = layout.row()
        preview.enabled = not brush.ACTIVE and not context.screen.is_animation_playing
        preview.operator("formation_fix.preview_game", icon="PLAY")
        layout.prop(p,"tool",text="")
        head=layout.column()
        head.enabled=not brush.ACTIVE
        head.prop(p,"margin",text="Area margin (m)")
        if hasattr(s,"rcsa_safety_boundary_object"):
            bound=s.rcsa_safety_boundary_object or bpy.data.objects.get("Area_Flight")
            layout.label(text=bound.name if bound else f"±{s.rcsa_safety_area_x:g} / ±{s.rcsa_safety_area_y:g} / Z {s.rcsa_safety_alt_min:g}–{2*s.rcsa_safety_alt_max:g} m")

        if p.tool=="8":
            brush.panel(layout,context)
        elif p.tool!="7":
            layout.label(text=f"Frame {s.frame_current}    |    {len(c.all_objects) if c else 0} objects")
            draw_tools(layout,p,context)
        elif c is None:
            layout.label(text="Choose RCSA Target Folder",icon='INFO')
        else:
            box=layout.box()
            box.label(text=f"{c.name}  |  {len(c.all_objects)} objects")
            box.label(text=f"Frame {s.frame_current}   /   {s.render.fps/s.render.fps_base:g} fps")
            box.label(text=f"{s.rcsa_safety_prox_dist:g} m    |    {s.rcsa_safety_vel_xyz:g} m/s")
            layout.prop(p,"fix_selected",toggle=True)
            if p.fix_selected:
                layout.label(text=f"{len(selection.drones(context))} selected | Others read-only")
                layout.label(text="Moving neighbors sampled at ¼ frame")
            layout.prop(p,"fix_keep_frames",toggle=True)
            if p.fix_keep_frames:
                layout.label(text="Keep timing and light keys")
            else:
                layout.label(text="May shift later keys",icon="INFO")
                layout.prop(wm,"formation_light",text="Bake Light")
            layout.label(text="Place playhead between pose keys")
            layout.label(text="Save a copy before applying")
            row=layout.column(align=True)
            row.enabled=context.mode=='OBJECT' and not (context.screen and context.screen.is_animation_playing)
            row.scale_y=1.3
            if p.fix_selected and not selection.drones(context): row.enabled=False
            row.operator("formation_fix.run",text="Preview",icon='VIEWZOOM').preview=True
            row.operator("formation_fix.run",text="Fix Timeline",icon='TIME').preview=False
        if wm.formation_status:
            box=layout.box()
            import textwrap
            for part in wm.formation_status.split(" | "):
                for line in textwrap.wrap(part,width=30):
                    box.label(text=line)
        layout.separator()
        if not brush.ACTIVE: layout.operator("formation_fix.update_zip",icon='FILE_FOLDER')

classes=(FORMATION_Settings,FORMATION_OT_make,FORMATION_OT_fix,FORMATION_OT_update,FORMATION_OT_game,FORMATION_PT_main)
from . import brush

def register():
    bpy.types.WindowManager.formation_light=bpy.props.EnumProperty(items=[
        ('STRETCH','Stretch','ยืดจังหวะไฟตามช่วงใหม่'),
        ('KEEP','Keep','คงคีย์ไฟไว้เฟรมเดิม')],default='STRETCH')
    bpy.types.WindowManager.formation_status=bpy.props.StringProperty(options={'SKIP_SAVE'})
    for cls in classes:
        bpy.utils.register_class(cls)
    bpy.types.Scene.formation_kit=PointerProperty(type=FORMATION_Settings)

    brush.register()

def unregister():
    brush.unregister()
    del bpy.types.Scene.formation_kit
    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)
    del bpy.types.WindowManager.formation_status
    del bpy.types.WindowManager.formation_light
