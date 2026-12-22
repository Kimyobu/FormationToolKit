"""Position-only edits for existing, selected RCSA objects."""
import math
import numpy as np


def drones(context):
    return [o for o in context.selected_objects
            if getattr(getattr(o, 'rcsa', None), 'is_drone', False)]


def partition(context, ordered):
    chosen = set(drones(context))
    if not chosen:
        raise ValueError("Select RCSA drones in Object Mode first.")
    if chosen.difference(ordered):
        raise ValueError("Select drones from the active RCSA Target Folder only.")
    return ([o for o in ordered if o in chosen],
            [o for o in ordered if o not in chosen])


def location_channels(obj):
    ad = obj.animation_data
    if not ad:
        return set()
    if ad.nla_tracks or any(f.data_path == 'location' for f in ad.drivers):
        raise ValueError(f"{obj.name}: check NLA tracks or location drivers.")
    action = ad.action
    if not action:
        return set()
    if action.library or action.users - int(action.use_fake_user) > 1:
        raise ValueError(f"{obj.name}: use an editable, single-user action.")
    if hasattr(ad, 'action_slot_handle') and getattr(action,'is_action_layered',hasattr(action,'layers')):
        curves = [f for layer in action.layers for strip in layer.strips
                  for bag in getattr(strip,'channelbags',())
                  if bag.slot_handle == ad.action_slot_handle for f in bag.fcurves]
    else:
        curves = getattr(action, 'fcurves', ())
    channels = set()
    for f in curves:
        if f.data_path != 'location':
            continue
        if f.lock or f.mute or f.modifiers or f.sampled_points or (f.group and f.group.lock):
            raise ValueError(f"{obj.name}: location curves must be editable.")
        if f.keyframe_points:
            channels.add(f.array_index)
    return channels


def apply(scene, chosen, others, points, preview, show):
    if not chosen or len(chosen) != len(points):
        raise ValueError("Formation must have exactly one point per selected drone.")
    frame = scene.frame_current
    if scene.frame_subframe:
        raise ValueError("Move to an integer frame.")
    from . import signature
    watched=list(scene.rcsa_drones_collection.all_objects)
    before=signature(scene,watched)
    pending = []
    for obj in chosen:
        if (obj.library or obj.parent or obj.constraints or obj.children
                or len(obj.users_scene) != 1 or any(obj.lock_location)
                or obj.delta_location.length > 1e-7):
            raise ValueError(f"{obj.name}: need an independent drone with unlocked location.")
        pending.append((obj, location_channels(obj), tuple(obj.location)))

    # Deterministic nearest remaining point, with drone numbers breaking ties.
    targets = [tuple(row) for row in points.astype(np.float32)]
    remaining = np.asarray(targets, dtype=float)
    assignments = []
    for index,(obj, channels, start) in enumerate(pending):
        diff = remaining-start
        idx = int(np.einsum("ij,ij->i",diff,diff).argmin())
        assignments.append((obj, channels, targets[idx]))
        remaining[idx] = np.inf
        if index%32 == 0:
            yield f"Matching {index+1}/{len(pending)}",.4*index/len(pending)
    from .spatial import nearest
    from .jobs import Transaction
    fixed = np.asarray([tuple(obj.matrix_world.translation) for obj in others])
    spacing = nearest(np.asarray(targets))
    if len(fixed):
        for index,point in enumerate(targets):
            spacing = min(spacing,np.linalg.norm(fixed-point,axis=1).min())
            if index%32==0:
                yield "Checking neighbors",.4+.2*index/len(targets)
    info = ['Preview' if preview else 'Keyed location', f'{len(chosen)} selected',
            f'Frame {frame}', f'{len(others)} unchanged']
    if math.isfinite(spacing):
        info.append(f'Nearest to selected {spacing:.4f} m')
        if spacing < scene.rcsa_safety_prox_dist:
            info.append('WARNING: endpoint spacing below RCSA minimum')
    info.append('Paths not checked')
    if preview:
        return show(info)
    if (frame!=scene.frame_current or list(scene.rcsa_drones_collection.all_objects)!=watched
            or signature(scene,watched)!=before):
        raise ValueError("Scene changed. Run again.")
    with Transaction() as tx:
        for index,(obj,channels,target) in enumerate(assignments):
            tx.edit(obj)
            if frame > 0:
                for axis in range(3):
                    if axis not in channels:
                        if not obj.keyframe_insert(data_path='location', index=axis, frame=0):
                            raise RuntimeError(f"Cannot store initial pose on {obj.name}. Undo.")
            obj.location = target
            if not obj.keyframe_insert(data_path='location', frame=frame):
                raise RuntimeError(f"Cannot key {obj.name}. Undo.")
            if index%24==0:
                yield "Writing selected",.6+.4*index/len(assignments)
        tx.committed=True
    scene.frame_set(frame)
    show(info)


# Beta animation tools. Group tags travel with the RCSA objects.
import bpy
from . import jobs, timeline
from .spatial import candidates, nearest

GROUP = "formation_led_group"


def members(scene):
    coll=getattr(scene,"rcsa_drones_collection",None)
    return [o for o in coll.all_objects if getattr(getattr(o,"rcsa",None),"is_drone",False)] if coll else []


def analyze(scene, objects, start, end):
    from .boundary import FlightBox
    from . import signature
    original=scene.frame_current,scene.frame_subframe
    before=signature(scene,objects)
    poses=[]
    try:
        for t in (start,end):
            scene.frame_set(t)
            poses.append(np.array([tuple(o.matrix_world.translation) for o in objects]))
    finally:
        scene.frame_set(original[0],subframe=original[1])
    a,b=poses
    fps=scene.render.fps/scene.render.fps_base
    gap=scene.rcsa_safety_prox_dist
    speed=scene.rcsa_safety_vel_xyz
    if min(speed,gap)<=0 or not np.isfinite(poses).all():
        raise ValueError("Check RCSA limits and coordinates")
    box=FlightBox(scene)
    longest=timeline.norm(b-a)
    conflicts=0
    for i,j in candidates(a,b,gap):
        d=timeline.closest(a[i]-a[j],b[i]-b[j])[0]
        conflicts+=int((d<gap).sum())
        yield "Checking straight paths",.25
    # Lower bound even if every destination can be reassigned.
    col=np.full(len(a),np.inf)
    bound=0.
    for h in range(0,len(a),32):
        dist=timeline.norm(a[h:h+32,None]-b)
        col=np.minimum(col,dist.min(0))
        bound=max(bound,dist.min(1).max())
        yield "Checking reachable destinations",.3+.65*h/len(a)
    if members(scene)!=objects or signature(scene,objects)!=before:
        return "Scene changed. Analyze again."
    bound=max(bound,col.max())
    available=(end-start)/fps
    minimum=min(nearest(a),nearest(b))
    if box.outside(a)+box.outside(b): advice="Check flight area"
    elif minimum<gap: advice="Check endpoint spacing"
    elif bound>speed*available: advice="Too far even rematched. Extend time or pre-position separate groups"
    elif longest.max()>speed*available: advice="Try Optimize Assignment or extend time"
    elif conflicts: advice="Try Auto 3D in Fix Timeline"
    else: advice="Straight morph feasible under shown limits"
    return (f"{len(objects)} drones / {start}-{end} / {available:.2f} s | {advice} | "
            f"Fixed IDs need >= {math.ceil(longest.max()*fps/speed)/fps:.2f} s ({objects[longest.argmax()].name}) | "
            f"Free rematch lower bound {math.ceil(bound*fps/speed)/fps:.2f} s | "
            f"Endpoint min {minimum:.7f} m | Straight conflicts {conflicts} pairs | "
            "Linear estimate only. Includes dark drones.")


def fade(scene,objects,start,end,source,target,check_only=False):
    from RCSA_UI_Design_V1 import rcsa_set_object_color_keyframe
    from . import clear_preview
    if source==target or not all(any(o.get(GROUP)==g for o in objects) for g in (source,target)):
        raise ValueError("Choose two different nonempty groups")
    plan=[]
    for o in objects:
        if o.get(GROUP) not in (source,target): continue
        ad=o.animation_data
        if o.library or o.type!="MESH" or len(o.users_scene)!=1 or (ad and (ad.drivers or ad.nla_tracks or (ad.action and ad.action.library))):
            raise ValueError("Need editable RCSA mesh and simple animation: "+o.name)
        base=tuple(o.get("rcsa_light_base_color",o.color))
        for fc in timeline.curves(o):
            if fc.data_path!="color": continue
            if fc.lock or fc.mute or fc.modifiers or fc.sampled_points or any(start<k.co.x<end for k in fc.keyframe_points):
                raise ValueError("Check LED keys inside fade or locked curves: "+o.name)
        on=(*base[:3],1.)
        off=(0.,0.,0.,1.)
        plan.append((o,on,off) if o.get(GROUP)==source else (o,off,on))
    if check_only: return
    clear_preview()
    original=scene.frame_current,scene.frame_subframe
    try:
        with jobs.Transaction() as tx:
            for i,(obj,left,right) in enumerate(plan):
                tx.edit(obj)
                for frame,color in ((start,left),(end,right)):
                    rcsa_set_object_color_keyframe(obj,color,frame,update_base=False)
                channels=set()
                for fc in timeline.curves(obj):
                    if fc.data_path!="color": continue
                    keys={k.co.x:k for k in fc.keyframe_points}
                    if start not in keys or end not in keys:
                        raise ValueError("Missing LED key: "+obj.name)
                    keys[start].interpolation="LINEAR"
                    fc.update()
                    channels.add(fc.array_index)
                    if any(abs(fc.evaluate(t)-v[fc.array_index])>1e-5 for t,v in ((start,left),(end,right))):
                        raise ValueError("LED value mismatch: "+obj.name)
                if channels!=set(range(4)): raise ValueError("Incomplete LED channels: "+obj.name)
                if i%20==0: yield "Writing RCSA LED keys",(i+1)/len(plan)
            tx.committed=True
    finally:
        scene.frame_set(original[0],subframe=original[1])
    return f"LED {source} to {target}, {len(plan)} drones / {start}-{end} | Positions unchanged. Check all flight paths."


class AnimationTool(jobs.Job,bpy.types.Operator):
    bl_idname="formation_fix.animation_tool"
    bl_label="Animation Tools (Beta)"
    bl_options={'UNDO'}
    action: bpy.props.StringProperty()
    group: bpy.props.StringProperty()

    def invoke(self,context,event):
        if self.action=="BAKE_FX":
            return context.window_manager.invoke_confirm(self,event,message="Write LED keys inside the chosen range?")
        if self.action in {"FADE","SPLIT"}:
            message="Replace LED keys at both endpoints?" if self.action=="FADE" else "Replace all group tags?"
            return context.window_manager.invoke_confirm(self,event,message=message)
        return self.execute(context)

    def execute(self,context):
        s=context.scene
        p=s.formation_kit
        ds=members(s)
        wm=context.window_manager
        try:
            if jobs.active or context.mode!="OBJECT" or not ds:
                raise ValueError("Wait for jobs, use Object Mode and choose RCSA drones")
            if self.action in {"CHECK_FX","BAKE_FX"}:
                steps=light_bake(s,p,self.action=="CHECK_FX")
                if not bpy.app.background: return self.begin(context,steps)
                wm.formation_status=jobs.run_sync(steps)
            elif self.action in {"PREVIEW_MOTION","BAKE_MOTION"}:
                steps=motion(s,ds,p,self.action=="PREVIEW_MOTION")
                if not bpy.app.background: return self.begin(context,steps)
                wm.formation_status=jobs.run_sync(steps)
            elif self.action in {"FADE","ANALYZE"}:
                if p.anim_end<=p.anim_start: raise ValueError("End must follow Start")
                args=(s,ds,p.anim_start,p.anim_end)
                steps=analyze(*args) if self.action=="ANALYZE" else fade(*args,p.anim_from,p.anim_to)
                if not bpy.app.background: return self.begin(context,steps)
                wm.formation_status=jobs.run_sync(steps)
            elif self.action=="SELECT":
                pick=[o for o in ds if o.get(GROUP)==self.group]
                if not pick or any(not o.visible_get() or o.hide_select for o in pick):
                    raise ValueError("Group empty or hidden")
                for o in list(context.selected_objects): o.select_set(False)
                for o in pick: o.select_set(True)
                context.view_layer.objects.active=pick[0]
                wm.formation_status=f"Selected {len(pick)} in {self.group}"
            elif self.action in {"SET","SPLIT"}:
                import re
                split=self.action=="SPLIT"
                chosen=ds if split else partition(context,ds)[0]
                if any(o.library for o in chosen): raise ValueError("Linked drones")
                if split:
                    if not 0<p.anim_count<len(ds): raise ValueError("Leave drones for both groups")
                    chosen.sort(key=lambda o:(int(next(iter(re.findall(r"\d+",o.name)),0)),o.name))
                for i,o in enumerate(chosen):
                    if split: o[GROUP]="A" if i<p.anim_count else "B"
                    elif self.group: o[GROUP]=self.group
                    elif GROUP in o: del o[GROUP]
                wm.formation_status=f"Updated tags on {len(chosen)} drones"
            return {'FINISHED'}
        except Exception as exc:
            wm.formation_status=str(exc)
            self.report({'WARNING'},str(exc))
            return {'CANCELLED'}


def animation_panel(layout,context):
    p=context.scene.formation_kit
    ds=members(context.scene)
    def button(row,label,action,group=""):
        op=row.operator("formation_fix.animation_tool",text=label)
        op.action=action
        op.group=group
    layout.label(text=f"Animation Beta / {len(ds)} drones")
    row=layout.row(align=True)
    row.prop(p,"anim_start",text="Start")
    row.prop(p,"anim_end",text="End")
    button(layout,"Analyze Formation","ANALYZE")
    box=layout.box()
    box.label(text="Groups / one tag per drone")
    box.prop(p,"anim_count",text="A count")
    button(box,"Split all by number into A + B","SPLIT")
    for g in "ABC":
        row=box.row(align=True)
        row.label(text=f"{g}  {sum(o.get(GROUP)==g for o in ds)}")
        button(row,"Assign","SET",g)
        button(row,"Select","SELECT",g)
    button(box,"Clear selected tags","SET")
    row=layout.row()
    row.prop(p,"anim_from",text="From")
    row.prop(p,"anim_to",text="To")
    layout.label(text="LED only. Pre-position both groups.")
    layout.label(text="Uses base colors. Replaces end keys.")
    button(layout,"Generate Crossfade","FADE")

MOTIONS="SINE_WAVE NOISE_WAVE BIRD_FLAP RIPPLE FLAG BREATH TWIST ORBIT BOB SWAY"


def movement(base, p, count):
    """Dimensionless displacements. Endpoints return to the starting pose."""
    q=base-base.mean(0)
    x,y,z=q.T
    width=max(abs(x).max(),.001)
    radius=timeline.norm(q)
    r=max(radius.max(),.001)
    phase=2*np.pi/p.motion_length
    rng=np.random.default_rng(p.motion_seed)
    modes=rng.normal(size=(6,3))
    phases=phase*(q@modes.T)+rng.uniform(0,2*np.pi,6)
    for i in range(count+1):
        u=i/count
        t=u*2*np.pi*p.motion_cycles
        v=np.zeros_like(base)
        kind=p.motion_kind
        axis="XYZ".index(p.motion_axis)
        if kind=="SINE_WAVE":
            v[:,axis]=np.sin(phase*x-t)
        elif kind=="NOISE_WAVE":
            v[:,axis]=np.sin(phases+t*np.arange(1,7)/3).mean(1)
        elif kind=="BIRD_FLAP":
            wing=abs(x)/width
            v[:,axis]=wing*np.sin(t-wing*p.motion_flex)+.12*np.sin(t)
        elif kind=="RIPPLE":
            v[:,axis]=np.sin(phase*radius-t)
        elif kind=="FLAG":
            v[:,axis]=(.5+.5*x/width)*np.sin(phase*x-t+.25*phase*z)
        elif kind=="BREATH":
            v=q/r*np.sin(t)
        elif kind=="TWIST":
            v[:,0]=-y/r*np.sin(t+z*phase)
            v[:,1]=x/r*np.sin(t+z*phase)
        elif kind=="ORBIT":
            v[:,0]=np.cos(t)
            v[:,2]=np.sin(t)
        elif kind=="BOB":
            v[:,axis]=np.sin(t)
        elif kind=="SWAY":
            v[:,axis]=(z-z.min())/max(np.ptp(z),.001)*np.sin(t)
        yield v*min(1.,(1-np.cos(np.pi*min(1.,min(i,count-i)/max(1,count*.15))))/2)


def motion(scene,objects,p,preview,info=None):
    from . import signature,clear_preview
    from .boundary import FlightBox
    chosen,others=partition(bpy.context,objects)
    start,end=p.anim_start,p.anim_end
    n=end-start
    if n<max(8,p.motion_cycles*8): raise ValueError("Use at least 8 frames per cycle")
    if (n+1)*len(objects)>2000000: raise ValueError("Split into shorter clips (2M samples max)")
    speed=scene.rcsa_safety_vel_xyz
    gap=scene.rcsa_safety_prox_dist
    fps=scene.render.fps/scene.render.fps_base
    box=FlightBox(scene)
    if box.error or min(speed,gap)<=0: raise ValueError(box.error or "Check RCSA limits")
    stamp=signature(scene,objects)
    def sample(o,editing):
        if o.parent or o.constraints or o.delta_location.length or (editing and
                (o.library or len(o.users_scene)!=1 or any(o.lock_location))):
            raise ValueError("Need simple XYZ objects: "+o.name)
        location_channels(o)
        data=np.tile(np.array(tuple(o.location)),(1 if editing else n+1,1))
        for fc in timeline.curves(o):
            if fc.data_path!="location" or not fc.keyframe_points: continue
            keys=fc.keyframe_points
            if editing:
                if any(start<k.co.x<end for k in keys) or abs(fc.evaluate(start)-fc.evaluate(end))>1e-6:
                    raise ValueError("Choose a hold with no interior location keys: "+o.name)
                data[0,fc.array_index]=fc.evaluate(start)
            else:
                if any(k.co.x%1 or k.interpolation!="LINEAR" for k in keys) and len(keys)>1:
                    raise ValueError("Select moving neighbors or use linear integer keys: "+o.name)
                data[:,fc.array_index]=[fc.evaluate(t) for t in range(start,end+1)]
        return data
    base=np.array([sample(o,True)[0] for o in chosen])
    fixed=np.empty((n+1,len(others),3))
    for j,o in enumerate(others):
        fixed[:,j]=sample(o,False)
        if j%32==0: yield "Reading neighbors",.05
    delta=np.empty((n+1,len(base),3))
    for i,v in enumerate(movement(base,p,n)):
        delta[i]=v*p.motion_amp
        if i%32==0: yield "Building motion",.1
    raw=timeline.norm(np.diff(delta,axis=0)).max()*fps
    if raw<1e-7: raise ValueError("No movement. Change effect, axis or duration.")
    if info is not None: info["raw"]=raw
    scale=min(1.,speed*.995/raw) if p.motion_limit else 1.
    path=(base+delta*scale).astype(np.float32).astype(float)
    peak=timeline.norm(np.diff(path,axis=0)).max()*fps
    report=(f"{p.motion_kind} / {len(base)} drones / {n/fps:.2f} s | Requested peak {raw:.4f} m/s"
            f" | Applied scale {scale:.1%} | Peak {peak:.6f} / {speed:g} m/s")
    if not np.isfinite(fixed).all(): return "Check neighboring coordinates"
    if not np.isfinite(path).all() or peak>speed: return "Blocked: speed. Enable Auto Limit or extend End. | "+report
    if box.outside(path): return "Blocked: outside flight area | "+report
    minimum=np.inf
    all_objects=chosen+others
    a=np.vstack((path[0],fixed[0]))
    for h in range(n):
        b=np.vstack((path[h+1],fixed[h+1]))
        for i,j in candidates(a,b,gap):
            d=timeline.closest(a[i]-a[j],b[i]-b[j])[0]
            minimum=min(minimum,d.min())
            if d.min()<gap:
                k=d.argmin()
                return (f"Blocked: {all_objects[i[k]].name} / {all_objects[j[k]].name} "
                        f"{d[k]:.6f} m at {start+h}-{start+h+1}. Reduce amplitude or increase spacing. | "+report)
        a=b
        yield f"Checking {h+1}/{n}",.15+.45*(h+1)/n
    report+=f" | Min {minimum:.6f} m" if np.isfinite(minimum) else ""
    if preview: return "Preview | "+report
    if members(scene)!=objects or signature(scene,objects)!=stamp: return "Scene changed. Preview again."
    clear_preview()
    with jobs.Transaction() as tx:
        for j,o in enumerate(chosen):
            tx.edit(o)
            o.location=base[j]
            if not o.keyframe_insert(data_path="location",frame=start):
                raise ValueError("Cannot key "+o.name)
            curves=[fc for fc in timeline.curves(o) if fc.data_path=="location"]
            if len(curves)!=3: raise ValueError("Invalid channels: "+o.name)
            for fc in curves:
                values=path[:,j,fc.array_index]
                for k in fc.keyframe_points:
                    if k.co.x==start: k.interpolation="LINEAR"
                for i in range(1,n+1):
                    key=fc.keyframe_points.insert(start+i,float(values[i]),options={'FAST'})
                    if i<n: key.interpolation='LINEAR'
                fc.update()
                if any(fc.evaluate(start+i)!=v for i,v in enumerate(values)):
                    raise ValueError("Readback failed: "+o.name)
            if j%8==0: yield f"Baking {j+1}/{len(base)}",.6+.39*(j+1)/len(base)
        tx.committed=True
    scene.frame_set(scene.frame_current,subframe=scene.frame_subframe)
    return "Baked | "+report


def motion_panel(layout,context):
    p=context.scene.formation_kit
    if not hasattr(context.scene,"rcsa_safety_vel_xyz"):
        layout.label(text="Enable RCSA EDU first")
        return
    layout.label(text=f"{len(drones(context))} selected / RCSA {context.scene.rcsa_safety_vel_xyz:g} m/s")
    layout.prop(p,"motion_kind",text="Motion")
    row=layout.row(align=True)
    row.prop(p,"anim_start",text="Start")
    row.prop(p,"anim_end",text="End")
    layout.prop(p,"motion_amp")
    layout.prop(p,"motion_cycles")
    if p.motion_kind not in {"BREATH","TWIST","ORBIT"}: layout.prop(p,"motion_axis",text="Move Axis")
    if p.motion_kind in {"SINE_WAVE","NOISE_WAVE","FLAG","RIPPLE","TWIST"}: layout.prop(p,"motion_length")
    if p.motion_kind=="NOISE_WAVE": layout.prop(p,"motion_seed")
    if p.motion_kind=="BIRD_FLAP": layout.prop(p,"motion_flex")
    layout.prop(p,"motion_limit")
    layout.label(text="Use a hold without interior XYZ keys")
    layout.label(text="Returns to initial pose. LED unchanged.")
    for action,label in (("PREVIEW_MOTION","Preview Motion"),("BAKE_MOTION","Bake Motion")):
        layout.operator("formation_fix.animation_tool",text=label).action=action


# Shared RCSA light controls and extra procedural effects.
LIGHTS="AURORA RADAR HEARTBEAT COMET RIPPLE TWINKLE RAINBOW"


def light_targets(scene,p):
    ds=members(scene)
    if p.fx_scope=="SELECTED":
        ds=partition(bpy.context,ds)[0]
    elif p.fx_scope!="ALL":
        ds=[o for o in ds if o.get(GROUP)==p.fx_scope]
    if not ds: raise ValueError("No drones in this scope")
    return ds


def gradient_signature(scene):
    node=effect_node(scene)
    if not node: return None
    ramp=node.color_ramp
    return (ramp.interpolation,ramp.color_mode,ramp.hue_interpolation,
            tuple((e.position,tuple(e.color)) for e in ramp.elements))


AXIS_EFFECTS={"AURORA","COMET","RAINBOW"}


def light_values(points,p,frames,colors,ramp=None):
    """Use the start pose for a pattern that travels with each drone."""
    q=points-points.mean(0)
    x,y,z=q.T
    scale=max(float(np.ptp(q,axis=0).max()),.001)
    x,y,z=x/scale,y/scale,z/scale
    if p.fx_kind in AXIS_EFFECTS:
        primary="XYZ".index(p.fx_axis)
        cross=[i for i in (2,1,0) if i!=primary]
        x=q[:,primary]/scale
        z=q[:,cross[0]]/scale
        if np.ptp(z)<1e-6: z=q[:,cross[1]]/scale
    elif np.ptp(z)<1e-6: z=y
    r=np.hypot(x,z)
    angle=np.arctan2(z,x)/(2*np.pi)
    t=np.linspace(0,p.fx_cycles,frames)[:,None]
    if p.fx_reverse: t=-t
    kind=p.fx_kind
    tau=2*np.pi
    if kind=="RAINBOW":
        h=t+x*p.fx_bands
        if ramp is None:
            rgb=.5+.5*np.cos(tau*(h[:,:,None]+np.array([0,-1/3,1/3])))
        else:
            w=h%1
    else:
        if kind=="TWINKLE":
            rng=np.random.default_rng(p.fx_seed)
            w=(.5+.5*np.cos(tau*(t*rng.integers(1,4,len(x))+rng.random(len(x)))))**5
        elif kind=="HEARTBEAT":
            u=t%1
            w=np.exp(-((u-.2)/.065)**2)+.6*np.exp(-((u-.42)/.09)**2)
            w=np.broadcast_to(w,(frames,len(x)))
        elif kind=="RADAR":
            w=np.exp(-((t-angle*p.fx_bands)%1)*6)
        elif kind=="COMET":
            w=np.exp(-((t-(x+.5)*.8)%1)*9)
        elif kind=="RIPPLE":
            w=(.5+.5*np.cos(tau*(r*p.fx_bands-t)))**3
        else:
            w=.5+.5*np.sin(tau*(x*p.fx_bands-t+.18*np.sin(tau*(z+t))))
        w=np.clip(w,0,1)
        if ramp is None:
            rgb=colors[0]+w[:,:,None]*(colors[1]-colors[0])
    if ramp is not None:
        # Sample the native ramp so even closely spaced constant stops remain exact.
        levels,inverse=np.unique(w.astype(np.float32).ravel(),return_inverse=True)
        palette=np.array([ramp.evaluate(float(level))[:3] for level in levels])
        rgb=palette[inverse].reshape(frames,len(points),3)
    fade=min(p.fx_fade,(frames-1)//2)
    if fade:
        u=np.arange(frames)
        rgb*=np.minimum(1,np.minimum(u,frames-1-u)/fade)[:,None,None]
    return np.clip(rgb*p.fx_brightness,0,1).astype(np.float32)


def light_bake(scene,p,check):
    from . import clear_preview
    from RCSA_UI_Design_V1 import rcsa_set_object_color_keyframe
    ds=light_targets(scene,p)
    start,end=scene.rcsa_light_start_frame,scene.rcsa_light_end_frame
    n=end-start+1
    if n<2: raise ValueError("End must follow Start")
    if n*len(ds)>1000000: raise ValueError("Shorten the clip or split groups (1M samples max)")
    original=scene.frame_current,scene.frame_subframe
    colors=np.array([scene.rcsa_color_1[:3],scene.rcsa_color_2[:3]])
    for obj in ds:
        ad=obj.animation_data
        if obj.library or obj.type!="MESH" or len(obj.users_scene)!=1 or (ad and
                (ad.drivers or ad.nla_tracks or (ad.action and ad.action.library))):
            raise ValueError("Need simple editable RCSA drones: "+obj.name)
        for fc in timeline.curves(obj):
            if fc.data_path!="color": continue
            if fc.lock or fc.mute or fc.modifiers or fc.sampled_points or (fc.group and fc.group.lock):
                raise ValueError("Check LED channels: "+obj.name)
            if not p.fx_replace and any(start<k.co.x<end for k in fc.keyframe_points):
                raise ValueError("Existing LED keys inside range. Enable Replace Interior Keys to overwrite.")
    try:
        scene.frame_set(start)
        points=np.array([tuple(o.matrix_world.translation) for o in ds])
    finally:
        scene.frame_set(original[0],subframe=original[1])
    ramp=None
    if p.fx_gradient:
        node=effect_node(scene)
        if not node: raise ValueError("Add or select an RCSA palette" if p.fx_palette else "Click Create Color Ramp first")
        ramp=node.color_ramp
    values=light_values(points,p,n,colors,ramp)
    if not np.isfinite(values).all(): raise ValueError("Invalid color or position")
    report=f"{p.fx_kind} / {len(ds)} drones / {start}-{end} | {n*len(ds)} LED samples / {(n-1)*scene.render.fps_base/scene.render.fps:.2f} s"
    if ramp is not None: report+=f" | Custom Gradient ({len(ramp.elements)} stops)"
    if check: return "Ready | "+report
    clear_preview()
    try:
        with jobs.Transaction() as tx:
            for i,obj in enumerate(ds):
                tx.edit(obj)
                rcsa_set_object_color_keyframe(obj,(*values[0,i],1.),start,update_base=False)
                tracks=[f for f in timeline.curves(obj) if f.data_path=="color"]
                if sorted(f.array_index for f in tracks)!=list(range(4)):
                    raise ValueError("Missing LED channels on "+obj.name)
                for fc in tracks:
                    keys=fc.keyframe_points
                    if p.fx_replace:
                        for j in reversed(range(len(keys))):
                            if start<keys[j].co.x<end: keys.remove(keys[j],fast=True)
                    channel=values[:,i,fc.array_index] if fc.array_index<3 else np.ones(n)
                    for k,v in enumerate(channel):
                        key=keys.insert(start+k,float(v),options={'FAST'})
                        if k<n-1: key.interpolation="LINEAR"
                    fc.update()
                    if any(abs(fc.evaluate(start+k)-v)>1e-5 for k,v in enumerate(channel)):
                        raise ValueError("LED verification failed on "+obj.name)
                if i%4==0: yield f"LED {i+1}/{len(ds)}",(i+1)/len(ds)
            tx.committed=True
    finally:
        scene.frame_set(original[0],subframe=original[1])
    return "Baked | "+report


class Bloom(bpy.types.Operator):
    bl_idname="formation_fix.bloom"
    bl_label="RCSA Bloom"
    bl_description="Toggle RCSA Bloom. Enabling can rebuild compositor nodes"

    def invoke(self,context,event):
        scene=context.scene
        tree=getattr(scene,"compositing_node_group",None) or getattr(scene,"node_tree",None)
        if not scene.rcsa_bloom_enable and tree and tree.nodes:
            return context.window_manager.invoke_confirm(self,event,title="Enable RCSA Bloom?",
                message="RCSA rebuilds the compositor and replaces existing nodes.")
        return self.execute(context)

    def execute(self,context):
        return bpy.ops.rcsa.toggle_bloom()


def light_panel(layout,context):
    from types import SimpleNamespace
    import RCSA_UI_Design_V1 as rcsa
    s=context.scene
    p=s.formation_kit
    layout.prop(p,"fx_tab",expand=True)
    if p.fx_tab=="RCSA":
        rcsa.RCSA_PT_rcsa_light_effects.draw(SimpleNamespace(layout=PaletteLayout(layout)),context)
        return
    box=layout.box()
    box.label(text="Set Color / RCSA",icon="COLOR")
    if p.fx_tab=="EXTRA":
        box.prop(p,"fx_gradient",toggle=True)
    if p.fx_tab=="EXTRA" and p.fx_gradient:
        box.prop(p,"fx_palette",toggle=True)
        if p.fx_palette: palette_controls(box,s,rcsa)
        else: custom_controls(box,s,rcsa)
    elif p.fx_tab=="COLOR" or p.fx_kind!="RAINBOW":
        row=box.row(align=True)
        row.prop(s,"rcsa_color_1",text="")
        row.operator("rcsa.swap_colors",text="",icon="UV_SYNC_SELECT")
        row.prop(s,"rcsa_color_2",text="")
    if p.fx_tab=="COLOR":
        row=box.row(align=True)
        for i in (1,2):
            row.operator("rcsa.apply_simple_color",text=f"Apply {i}").color_index=i
        box.prop(s,"rcsa_custom_gradient",text="Custom Gradient")
        if s.rcsa_custom_gradient: custom_controls(box,s,rcsa)
        box.prop(s,"rcsa_custom_fade_axis" if s.rcsa_custom_gradient else "rcsa_fade_axis",text="Mode")
        box.operator("rcsa.fade_colors",text="Fade to")
        box.operator("rcsa.utility_set_keyframe",text="Set Keyframe (Current)")
        box.operator("rcsa.bake_color_modal",text="Bake Color Animation")
        return
    layout.prop(p,"fx_scope",text="Drones")
    layout.prop(p,"fx_kind",text="Effect")
    if p.fx_kind in AXIS_EFFECTS: layout.prop(p,"fx_axis",text="Move Axis")
    if p.fx_kind=="RAINBOW" and not p.fx_gradient: layout.label(text="Rainbow uses its own spectrum")
    row=layout.row(align=True)
    row.prop(s,"rcsa_light_start_frame",text="Start")
    row.prop(s,"rcsa_light_end_frame",text="End")
    layout.prop(p,"fx_cycles")
    if p.fx_kind in {"AURORA","RADAR","RIPPLE","RAINBOW"}: layout.prop(p,"fx_bands")
    if p.fx_kind=="TWINKLE": layout.prop(p,"fx_seed")
    layout.prop(p,"fx_brightness")
    layout.prop(p,"fx_fade")
    layout.prop(p,"fx_reverse")
    layout.prop(p,"fx_replace")
    layout.label(text="Bake replaces endpoint LED keys")
    for key,label in (("CHECK_FX","Check Lights"),("BAKE_FX","Bake Light Effects")):
        layout.operator("formation_fix.animation_tool",text=label).action=key


def effect_node(scene):
    import RCSA_UI_Design_V1 as rcsa
    if scene.formation_kit.fx_palette:
        return rcsa.get_active_color_ramp(scene)
    return rcsa.color_ramp.custom_ramp(scene)


class FORMATION_UL_palettes(bpy.types.UIList):
    def draw_item(self,context,layout,data,item,icon,active_data,active_propname,index):
        import RCSA_UI_Design_V1 as rcsa
        node=rcsa.rcsa_peek_palette_ramp(item)
        row=layout.split(factor=.46,align=True)
        row.prop(item,"name",text="",emboss=False)
        colors=row.row(align=True)
        if node:
            for i in range(7):
                colors.template_node_socket(color=node.color_ramp.evaluate(i/6))
        else:
            colors.label(text="Missing ramp")


def write_stops(ramp,stops):
    # Keep one element while rebuilding, avoiding index changes when stops cross.
    while len(ramp.elements)>1:
        ramp.elements.remove(ramp.elements[-1])
    ramp.elements[0].position=stops[0][0]
    ramp.elements[0].color=stops[0][1]
    for pos,color in stops[1:]:
        ramp.elements.new(pos).color=color


class RampTool(bpy.types.Operator):
    bl_idname="formation_fix.ramp"
    bl_label="Gradient Tools"
    bl_options={'UNDO'}
    action: bpy.props.EnumProperty(items=[("FLIP","Flip","Reverse stops"),
                                         ("RESET","Reset","Restore black to white"),
                                         ("LOAD","Copy to Custom","Replace Set Color gradient"),
                                         ("SAVE","Save as Palette","Add a new RCSA palette")])
    palette: bpy.props.BoolProperty(default=False)

    @classmethod
    def description(cls,context,properties):
        return {"FLIP":"Flip gradient","RESET":"Reset gradient to black and white",
                "LOAD":"Copy selected palette to Set Color","SAVE":"Save custom ramp as new RCSA palette"}.get(properties.action,"Gradient")

    def invoke(self,context,event):
        if self.action in {"RESET","LOAD"}:
            return context.window_manager.invoke_confirm(self,event,message="Replace the current gradient?")
        return self.execute(context)

    def execute(self,context):
        import RCSA_UI_Design_V1 as rcsa
        scene=context.scene
        node=rcsa.get_active_color_ramp(scene) if self.palette else rcsa.color_ramp.custom_ramp(scene)
        if not node:
            self.report({'WARNING'},"Create or select a color ramp first")
            return {'CANCELLED'}
        ramp=node.color_ramp
        if self.action=="FLIP":
            write_stops(ramp,[(1-e.position,tuple(e.color)) for e in reversed(list(ramp.elements))])
        elif self.action=="RESET":
            write_stops(ramp,[(0,(0,0,0,1)),(1,(1,1,1,1))])
            ramp.color_mode="RGB"
            ramp.interpolation="LINEAR"
            ramp.hue_interpolation="NEAR"
        else:
            if self.action=="SAVE":
                if bpy.ops.rcsa.add_palette()!={'FINISHED'}: return {'CANCELLED'}
                dest=rcsa.get_active_color_ramp(scene)
            else:
                dest=rcsa.color_ramp.ensure_custom_ramp(scene)
            if not dest: return {'CANCELLED'}
            out=dest.color_ramp
            write_stops(out,[(e.position,tuple(e.color)) for e in ramp.elements])
            out.color_mode=ramp.color_mode
            out.interpolation=ramp.interpolation
            out.hue_interpolation=ramp.hue_interpolation
        return {'FINISHED'}


def ramp_buttons(layout,node,palette):
    row=layout.row(align=True)
    op=row.operator("formation_fix.ramp",text="Flip",icon="ARROW_LEFTRIGHT")
    op.action="FLIP"
    op.palette=palette
    eye=row.row(align=True)
    eye.context_pointer_set("color_ramp",node.color_ramp)
    eye.operator("ui.eyedropper_colorramp",text="Pick",icon="EYEDROPPER")
    op=row.operator("formation_fix.ramp",text="Reset",icon="LOOP_BACK")
    op.action="RESET"
    op.palette=palette


def custom_controls(box,s,rcsa):
    node=rcsa.color_ramp.custom_ramp(s)
    if node: ramp_buttons(box,node,False)
    rcsa.color_ramp.draw_custom_colors(box,s)
    if node:
        op=box.operator("formation_fix.ramp",text="Save as RCSA Palette",icon="ADD")
        op.action="SAVE"
        op.palette=False


def palette_controls(box,s,rcsa):
    row=box.row()
    row.template_list("FORMATION_UL_palettes","fx",s,"rcsa_palettes",s,"rcsa_palette_index",rows=3)
    ops=row.column(align=True)
    for name,icon in [("add","ADD"),("remove","REMOVE"),("copy","DUPLICATE")]:
        ops.operator("rcsa."+name+"_palette",text="",icon=icon)
    node=rcsa.get_active_color_ramp(s)
    if node:
        box.label(text="Editing shared RCSA palette",icon="INFO")
        ramp_buttons(box,node,True)
        box.template_color_ramp(node,"color_ramp",expand=True)
        op=box.operator("formation_fix.ramp",text="Copy to Set Color",icon="COPYDOWN")
        op.action="LOAD"
        op.palette=True


class PaletteLayout:
    """Keep RCSA's effect controls while enhancing its embedded palette editor."""
    def __init__(self,layout):
        self.layout=layout

    def __getattr__(self,key):
        attr=getattr(self.layout,key)
        if key in {"box","column","row"}:
            return lambda *a,**kw: PaletteLayout(attr(*a,**kw))
        return attr

    def template_list(self,kind,*args,**kwargs):
        self.layout.template_list("FORMATION_UL_palettes" if kind=="RCSA_UL_palette_list" else kind,*args,**kwargs)

    def template_color_ramp(self,node,*args,**kwargs):
        ramp_buttons(self.layout,node,True)
        self.layout.template_color_ramp(node,*args,**kwargs)
