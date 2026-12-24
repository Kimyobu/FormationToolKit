"""Drone Brush – stroke geometry, viewport session and RCSA creation."""
import math
import time
from itertools import product
from collections import deque
import bpy
import numpy as np
from mathutils import Vector
from bpy.props import BoolProperty, EnumProperty, FloatProperty
from bpy_extras import view3d_utils as view
from bpy.app.handlers import persistent

ACTIVE = None
DRAFT = None
AXES = {'XZ':(0,2,1),'XY':(0,1,2),'YZ':(1,2,0)}

class BrushSettings(bpy.types.PropertyGroup):
    mode: EnumProperty(default='LIVE',items=[('HOLD','Hold','Preview strokes before creating drones'),('LIVE','Live','Add new drones as you draw')])
    kind: EnumProperty(items=[(k,k.title(),'') for k in ('FREEHAND','LINE','POLYLINE','BEZIER','DOT','ERASER')])
    plane: EnumProperty(items=[(k,k,'') for k in AXES]+[('VIEW','View','Face the viewport')],default='VIEW')
    brush_center: bpy.props.FloatVectorProperty(name="Center",size=3,subtype='XYZ',default=(0,0,25))
    depth: FloatProperty(default=0,precision=2)
    stabilizer: FloatProperty(min=0,max=.95,default=.35,subtype='FACTOR')
    smooth: FloatProperty(min=0,max=1,default=.3,subtype='FACTOR')
    mirror: BoolProperty(default=False)
    mirror_at: FloatProperty(default=0)
    snap: BoolProperty(default=False)
    grid: FloatProperty(default=1,min=.01)
    scope: EnumProperty(name="Erase",items=[
        ('SESSION','Session','Only drones drawn this session'),
        ('ALL','All Drones','Visible RCSA drones in Target Folder, including earlier sessions'),
        ('SELECTED','Selected Only','Only drones selected when starting the session')],default='SESSION')
    eraser: FloatProperty(default=1.5,min=.05)
    avoid: BoolProperty(default=True)
    lock: BoolProperty(default=True)

class Spatial:
    def __init__(self,gap):
        self.cell=max(gap,1e-5)
        self.d2=max(self.cell-0.000001,0)**2
        self.cells={}
    def key(self,p):
        return tuple(math.floor(x/self.cell) for x in p)
    def add(self,p):
        self.cells.setdefault(self.key(p),[]).append(p)
    def near(self,p):
        a,b,c=self.key(p)
        for k in product((a-1,a,a+1),(b-1,b,b+1),(c-1,c,c+1)):
            for q in self.cells.get(k,()):
                if math.dist(p,q)**2<self.d2: return True
        return False

def samples(path,step):
    if len(path)<2:
        yield from path
        return
    # Arc length samples independent of input event rate.
    a=np.array(path,dtype=float)
    lengths=np.linalg.norm(np.diff(a,axis=0),axis=1)
    cum=np.r_[0,lengths.cumsum()]
    total=cum[-1]
    if total<1e-6:
        yield path[0]
        return
    n=max(1,min(50000,int(total/step)))
    at=np.linspace(0,total,n+1)
    yield from map(tuple,np.column_stack([np.interp(at,cum,x) for x in a.T]).astype(np.float32).tolist())

def bezier(nodes):
    if len(nodes)<2: return [p for p,h in nodes]
    out=[]
    for (p,h),(q,g) in zip(nodes,nodes[1:]):
        a,b,c,d=map(Vector,(p,h,q,g))
        for k in range(32):
            t=k/32
            u=1-t
            out.append(tuple(u**3*a+3*u*u*t*b+3*u*t*t*(2*c-d)+t**3*c))
    return out+[nodes[-1][0]]

def smooth(path,value):
    if len(path)<3 or not value: return list(path)
    a=np.array(path,dtype=float)
    for _ in range(3):
        a[1:-1]=(1-value)*a[1:-1]+value*(a[:-2]+a[2:])*.5
    return list(map(tuple,a.tolist()))

def folder(scene):
    return scene.rcsa_drones_collection or bpy.data.collections.get('Drones')

def points_in(scene):
    c=folder(scene)
    return [tuple(o.matrix_world.translation) for o in c.all_objects] if c else []

def drawing_basis(rv,b):
    if b.plane=='VIEW':
        right,up,normal=(rv.view_rotation @ Vector(v) for v in ((1,0,0),(0,1,0),(0,0,1)))
        return right,up,normal,Vector(b.brush_center)
    axes=[Vector(v) for v in ((1,0,0),(0,1,0),(0,0,1))]
    right,up,normal=(axes[i] for i in AXES[b.plane])
    return right,up,normal,normal*b.depth


def reflected(p,axis,center):
    n=Vector(axis)
    return tuple(Vector(p)+2*(center-n.dot(Vector(p)))*n)


def stroke(path,p,b,basis):
    right,_,_,origin=basis
    return (tuple(path),tuple(p.color),tuple(right) if b.mirror else None,b.mirror_at+right.dot(origin))


def copies(point,axis,center):
    if axis is not None and abs(Vector(axis).dot(Vector(point))-center)>1e-5:
        return (point,reflected(point,axis,center))
    return (point,)


def reduce_groups(groups,target):
    # Keep pairs together for symmetric drawings. Prefer far-apart samples.
    if sum(map(len,groups))<=target: return [v for group in groups for v in group]
    pos=np.array([group[0][0] for group in groups])
    weights=np.array(list(map(len,groups)))
    left=target
    d=np.sum((pos-pos.mean(0))**2,axis=1)
    chosen=set()
    while left:
        mask=(weights<=left)&(d>=0)
        if not mask.any(): break
        if left%2 and (mask&(weights==1)).any(): mask &= weights==1
        k=int(np.argmax(np.where(mask,d,-1)))
        chosen.add(k)
        left-=int(weights[k])
        diff=pos-pos[k]
        dd=np.einsum('ij,ij->i',diff,diff)
        d=dd if len(chosen)==1 else np.minimum(d,dd)
        d[k]=-1
    return [v for i,g in enumerate(groups) if i in chosen for v in g]

class Drawing:
    def __init__(self,scene):
        from . import FlightBox
        self.scene=scene
        self.frame=scene.frame_current
        self.live=scene.drone_brush.mode=='LIVE'
        self.box=FlightBox(scene)
        self.strokes=[]
        self.undo=deque(maxlen=48)
        self.points=[]
        self.bad=[]
        self.blocked=points_in(scene) if self.live or scene.formation_kit.append else []
        self.objects={}
        self.hidden=set()
        self.originals={}
        self.selected=set()
        self.erase_from=None
        self.view_layer=bpy.context.view_layer
        c=folder(scene)
        if self.live and c:
            for o in c.all_objects:
                if (getattr(getattr(o,'rcsa',None),'is_drone',False) and o.type=='MESH'
                    and not o.library and not o.override_library and not o.children
                    and len(o.users_collection)==1 and len(o.users_scene)==1
                    and o.name in self.view_layer.objects and o.visible_get(view_layer=self.view_layer)):
                    self.originals[o]=tuple(o.matrix_world.translation)
                    if o.select_get(view_layer=self.view_layer): self.selected.add(o)
        self.fixed=[tuple(o.matrix_world.translation) for o in c.all_objects if o not in self.originals] if self.live and c else []
        self.pending=deque()
        self.serial=0
        self.reset_hash()
    def reset_hash(self):
        b=self.scene.drone_brush
        self.index=Spatial(self.scene.formation_kit.gap if b.avoid else 1e-5)
        for p in self.blocked: self.index.add(p)
        for p,col,token in self.points: self.index.add(p)
    def checkpoint(self):
        self.undo.append((self.strokes.copy(),self.points.copy(),self.bad.copy(),self.hidden.copy()))
    def validate(self,pair):
        b=self.scene.drone_brush
        if b.lock and self.box.outside(pair): return False
        if len(pair)==2 and math.dist(*pair)<self.index.cell-1e-6: return False
        return not any(self.index.near(q) for q in pair)
    def refresh(self,extra=None):
        if self.live: return
        p=self.scene.formation_kit
        self.points=[]
        self.bad=[]
        self.reset_hash()
        groups=[]
        for item in self.strokes+([extra] if extra else []):

            path,color,axis,center=item
            for q in samples(path,p.gap):
                pair=copies(q,axis,center)
                if self.validate(pair):
                    groups.append([(xyz,color,None) for xyz in pair])
                    for xyz in pair: self.index.add(xyz)
                elif len(self.bad)<500: self.bad.extend(pair)
        self.points=reduce_groups(groups,p.target)
    def accept(self,q,color,axis,center):
        pair=copies(q,axis,center)
        if len(self.points)+len(pair)>self.scene.formation_kit.target: return
        if not self.validate(pair):
            if len(self.bad)<500: self.bad.extend(pair)
            return
        for xyz in pair:
            self.serial+=1
            rec=(xyz,color,self.serial)
            self.points.append(rec)
            self.pending.append(rec)
            self.index.add(xyz)
    def live_path(self,item):
        path,color,axis,center=item
        for q in samples(path,self.scene.formation_kit.gap+0.00001):
            self.accept(q,color,axis,center)
    def reconcile(self):
        allowed={r[2] for r in self.points}
        for token,obj in list(self.objects.items()):
            if token not in allowed:
                if obj and obj.name in bpy.data.objects:
                    bpy.data.objects.remove(obj,do_unlink=True)
                del self.objects[token]
        self.pending=deque(r for r in self.points if r[2] not in self.objects)
        self.reset_hash()
    def back(self):
        if self.undo:
            self.strokes,self.points,self.bad,hidden=self.undo.pop()
            self.set_hidden(hidden)
            if self.live: self.reconcile()
            else: self.refresh()
    def set_hidden(self,desired):
        if not self.live: return
        for o in self.hidden ^ desired:
            try:
                o.hide_set(o in desired,view_layer=self.view_layer)
                if o not in desired and o in self.selected:
                    o.select_set(True,view_layer=self.view_layer)
            except (RuntimeError,ReferenceError): pass
        self.hidden=desired.copy()
        self.blocked=self.fixed+[pt for o,pt in self.originals.items() if o not in desired]
        self.reset_hash()

    def commit_erasures(self):
        c=folder(self.scene)
        count=0
        for o in list(self.hidden):
            if (c and o.name in c.all_objects and o.rcsa.is_drone and
                len(o.users_scene)==1 and len(o.users_collection)==1 and not o.children and not o.library):
                self.hidden.discard(o)
                bpy.data.objects.remove(o,do_unlink=True)
                count+=1
        if self.hidden: self.set_hidden(set())
        return count

    def erase(self,q,radius):
        if self.live:
            scope=self.scene.drone_brush.scope
            a=Vector(self.erase_from if self.erase_from is not None else q)
            delta=Vector(q)-a
            self.erase_from=q
            den=max(delta.length_squared,1e-15)
            def hit(point):
                v=Vector(point)-a
                t=max(0,min(1,v.dot(delta)/den))
                return (v-t*delta).length_squared<=radius*radius
            if scope!='SESSION':
                victims={o for o,pt in self.originals.items() if o not in self.hidden
                    and (scope=='ALL' or o in self.selected) and hit(pt)}
                if victims: self.set_hidden(self.hidden|victims)
            if scope!='SELECTED':
                remaining=[r for r in self.points if not hit(r[0])]
                if len(remaining)!=len(self.points):
                    self.points=remaining
                    self.reconcile()
        else:
            out=[]
            for path,color,axis,center in self.strokes:
                if len(path)>1:
                    line=list(samples(path,max(.03,radius*.25)))
                else: line=path
                inside=[any(math.dist(x,q)<=radius for x in copies(v,axis,center)) for v in line]
                if not any(inside):
                    out.append((path,color,axis,center))
                    continue
                part=[]
                for point,hit in zip(line,inside):
                    if hit:
                        if part: out.append((tuple(part),color,axis,center))
                        part=[]
                    else: part.append(point)
                if part: out.append((tuple(part),color,axis,center))
            self.strokes=out
            self.refresh()
    def tick(self):
        from RCSA_UI_Design_V1 import rcsa_prepare_created_drone
        p=self.scene.formation_kit
        deadline=time.perf_counter()+.012
        for _ in range(4):
            if not self.pending: break
            xyz,col,token=self.pending[0]
            if 'FINISHED' not in bpy.ops.rcsa.add_planning_sphere():
                return 'RCSA could not create a drone'
            obj=bpy.context.active_object
            if not obj or not obj.rcsa.is_drone: return 'Check RCSA target folder'
            self.objects[token]=obj
            self.pending.popleft()
            obj.location=xyz
            obj.scale=(p.radius,)*3
            rcsa_prepare_created_drone(obj,(*col,1.0))
            if p.keyframe:
                for key in ('location','color','scale'):
                    obj.keyframe_insert(data_path=key,frame=self.frame)
            if time.perf_counter()>deadline: break
        return ''
    def generate(self,wm):
        from . import engine1, FlightBox
        p=self.scene.formation_kit
        self.blocked=points_in(self.scene) if p.append else []
        self.box=FlightBox(self.scene)
        if self.box.error: return self.box.error
        self.refresh()
        if len(self.points)!=p.target:
            return f'Placed {len(self.points)} / {p.target}. Draw more or adjust Target.'
        wm.formation_status=''
        engine1(p,False,wm,self.points)
        if not wm.formation_status.startswith(('Reuse','Keep')):
            return wm.formation_status or 'Check input'
        return ''


def status(context,text):
    context.window_manager.formation_status=text

def project(region,rv,mouse,basis):
    _,_,normal,origin=basis
    v=view.region_2d_to_vector_3d(region,rv,mouse)
    denom=v.dot(normal)
    if abs(denom)<.0001: return None
    # Use the plane origin as a depth reference to avoid far-clip roundoff.
    o=view.region_2d_to_location_3d(region,rv,mouse,origin)
    q=o+v*((origin-o).dot(normal)/denom)
    if rv.is_perspective and (rv.view_matrix @ q).z>=0: return None
    return tuple(q)


def adjust(q,b,anchor,ctrl,shift,basis):
    right,up,_,origin=basis
    local=Vector(q)-origin
    x,y=local.dot(right),local.dot(up)
    if ctrl or b.snap:
        x,y=round(x/b.grid)*b.grid,round(y/b.grid)*b.grid
    if shift and anchor is not None:
        start=Vector(anchor)-origin
        a,c=start.dot(right),start.dot(up)
        angle=round(math.atan2(y-c,x-a)*4/math.pi)*math.pi/4
        dist=math.hypot(x-a,y-c)
        x,y=a+dist*math.cos(angle),c+dist*math.sin(angle)
    return tuple(origin+right*x+up*y)


def render(op):
    if op is not ACTIVE or bpy.context.area!=op.area: return
    import gpu
    from gpu_extras.batch import batch_for_shader
    d=op.data
    b=d.scene.drone_brush
    p=d.scene.formation_kit
    shader=gpu.shader.from_builtin('UNIFORM_COLOR')
    def draw(primitive,verts,color):
        if not verts: return
        batch=batch_for_shader(shader,primitive,{'pos':verts})
        shader.bind()
        shader.uniform_float('color',color)
        batch.draw(shader)
    previous_blend=gpu.state.blend_get()
    previous_depth=gpu.state.depth_test_get()
    try:
        gpu.state.blend_set('ALPHA')
        gpu.state.depth_test_set('NONE')
        lines=[]
        for path,col,axis,center in d.strokes+([op.ghost] if op.ghost else []):
            for a,z in zip(path,path[1:]):
                for x,y in zip(copies(a,axis,center) if axis is None else (a,reflected(a,axis,center)), (z,) if axis is None else (z,reflected(z,axis,center))):
                    lines.extend([x,y])
        draw('LINES',lines,(.08,.85,1,.72))
        gpu.state.point_size_set(7)
        colors={}
        for q,col,token in d.points:
            colors.setdefault(col,[]).append(q)
        for col,verts in colors.items(): draw('POINTS',verts,(*col,1))
        gpu.state.point_size_set(5)
        draw('POINTS',d.bad,(1,.04,.05,.95))
        if op.hover is not None:
            right,up,_,_=op.basis
            rad=b.eraser if op.erasing or b.kind=='ERASER' or op.resize else p.gap/2
            ring=[]
            for t in np.linspace(0,2*math.pi,49):
                q=Vector(op.hover)+rad*(right*math.cos(t)+up*math.sin(t))
                ring.append(tuple(q))
            draw('LINE_STRIP',ring,(1,.03,.03,1) if op.erasing or b.kind=='ERASER' or op.resize else (1,.65,.1,1))
    finally:
        gpu.state.point_size_set(1)
        gpu.state.blend_set(previous_blend)
        gpu.state.depth_test_set(previous_depth)

def hud(op):
    if op is not ACTIVE or bpy.context.area!=op.area: return
    import blf
    d=op.data
    p=d.scene.formation_kit
    b=d.scene.drone_brush
    label=f"{b.mode}   {b.kind}   {b.plane}    {len(d.points)} / {p.target}    Remaining {max(0,p.target-len(d.points))}"
    if d.live: label+=f"    Created {len(d.objects)}    Queued {len(d.pending)}"
    if d.live and (b.kind=='ERASER' or op.erasing or d.hidden):
        label+=f"    {b.scope}   Erased: {len(d.hidden)}"
    if op.resize is not None: label+=f"    Eraser {b.eraser:.2f} m"
    blf.size(0,16)
    blf.position(0,23,45,0)
    blf.color(0,.2,1,.85,1)
    blf.draw(0,label)
    blf.position(0,23,22,0)
    blf.size(0,13)
    blf.draw(0,op.hint or "Enter: finish stroke    Ctrl Z: undo    Esc: stop drawing")

def cleanup(op):
    global ACTIVE
    if not op: return
    if op.data.hidden: op.data.set_hidden(set())
    for h in op.handles:
        try: bpy.types.SpaceView3D.draw_handler_remove(h,'WINDOW')
        except Exception: pass
    op.handles=[]
    if op.timer:
        try: bpy.context.window_manager.event_timer_remove(op.timer)
        except Exception: pass
        op.timer=None
    try: op.area.tag_redraw()
    except Exception: pass
    if ACTIVE is op: ACTIVE=None

@persistent
def reset(*args):
    global DRAFT
    cleanup(ACTIVE)
    DRAFT=None

def validate(context):
    s=context.scene
    p=s.formation_kit
    if context.mode!='OBJECT' or context.screen and context.screen.is_animation_playing:
        return 'Stop playback and switch to Object Mode'
    if 'add_planning_sphere' not in dir(bpy.ops.rcsa): return 'Enable RCSA EDU first'
    if p.target<1 or p.gap<.001: return 'Set a positive Target and spacing (at least 0.001 m)'
    if p.maximum and p.target>p.maximum and (p.append or s.drone_brush.mode=='LIVE'):
        return 'Target exceeds Max new'
    c=folder(s)
    if not c and any(x.name.startswith('Drones.') for x in bpy.data.collections):
        return 'Select the RCSA Target Folder'
    if c and not (c.name=="Drones" or c.name.startswith("Drones.")):
        return 'Choose a Drones folder first'
    if c and (c.library or c.hide_viewport or c.hide_select or c not in list(s.collection.children_recursive)):
        return 'Use a visible, editable Drones folder'
    return ''

class FORMATION_OT_draw(bpy.types.Operator):
    bl_idname='formation_fix.draw'
    bl_label='Start Drawing'
    bl_options={'UNDO'}

    def invoke(self,context,event):
        global ACTIVE,DRAFT
        if ACTIVE or context.area.type!='VIEW_3D': return {'CANCELLED'}
        error=validate(context)
        if error:
            status(context,error)
            return {'CANCELLED'}
        s=context.scene
        b=s.drone_brush
        if DRAFT is not None and DRAFT.scene!=s: DRAFT=None
        if DRAFT is not None and b.mode=='LIVE':
            status(context,'Generate or clear Hold draft first')
            return {'CANCELLED'}
        self.data=DRAFT if DRAFT is not None else Drawing(s)
        if self.data.box.error:
            status(context,self.data.box.error)
            return {'CANCELLED'}
        if not self.data.live:
            from . import FlightBox
            self.data.box=FlightBox(s)
            if self.data.box.error:
                status(context,self.data.box.error)
                return {'CANCELLED'}
            self.data.frame=s.frame_current
            self.data.blocked=points_in(s) if s.formation_kit.append else []
            DRAFT=self.data
            self.data.refresh()
        self.area=context.area
        self.region=next(r for r in context.area.regions if r.type=='WINDOW')
        self.rv=context.space_data.region_3d
        self.basis=drawing_basis(self.rv,b)
        self.timer=None
        self.handles=[]
        self.drag=False
        self.erasing=False
        self.resize=None
        self.hover=None
        self.ghost=None
        self.nodes=[]
        self.line=[]
        self.hint=''
        self.last=None
        self.finish_pending=False
        self.commit_requested=False
        self.request=''
        self.dirty=False
        self.kind=b.kind
        self.live_last=None
        self.live_left=0
        self.last_update=0
        ACTIVE=self
        try:
            for fn,stage in ((render,'POST_VIEW'),(hud,'POST_PIXEL')):
                self.handles.append(bpy.types.SpaceView3D.draw_handler_add(fn,(self,),'WINDOW',stage))
            self.timer=context.window_manager.event_timer_add(.025,window=context.window)
            context.window_manager.modal_handler_add(self)
            status(context,'')
            self.area.tag_redraw()
            return {'RUNNING_MODAL'}
        except Exception as exc:
            cleanup(self)
            status(context,str(exc))
            return {'CANCELLED'}

    def preview(self,path):
        s=self.data.scene
        self.ghost=stroke(path,s.formation_kit,s.drone_brush,self.basis)
        self.dirty=True

    def commit(self,path):
        if not path: return
        s=self.data.scene
        d=self.data
        item=stroke(path,s.formation_kit,s.drone_brush,self.basis)
        d.checkpoint()
        if d.live: d.live_path(item)
        else:
            d.strokes.append(item)
            d.refresh()
        self.ghost=None
        self.dirty=False

    def finish_path(self,close=False):
        if self.nodes:
            seq=self.nodes+([self.nodes[0]] if close and len(self.nodes)>1 else [])
            self.commit(bezier(seq) if self.kind=='BEZIER' else [x[0] for x in seq])
        self.nodes=[]
        self.drag=False
        self.ghost=None
        self.dirty=False
        if not self.data.live: self.data.refresh()

    def free_live(self,q):
        s=self.data.scene
        p=s.formation_kit
        b=s.drone_brush
        args=stroke((),p,b,self.basis)[1:]
        if self.live_last is None:
            self.data.accept(q,*args)
            self.live_last=q
            self.live_left=p.gap+.00001
            return
        a=Vector(self.live_last)
        delta=Vector(q)-a
        length=delta.length
        if length<1e-7: return
        direction=delta.normalized()
        steps=0
        while self.live_left<=length and len(self.data.points)<p.target and steps<4096:
            self.data.accept(tuple(a+direction*self.live_left),*args)
            self.live_left+=p.gap+.00001
            steps+=1
        self.live_left=max(0,self.live_left-length)
        self.live_last=q

    def stop(self,context,abort=False):
        d=self.data
        if d.live and d.pending and not abort:
            self.finish_pending=True
            self.hint="Finishing queued drones..."
            return {'RUNNING_MODAL'}
        if not d.live: d.refresh()
        if not abort:
            removed=d.commit_erasures() if d.live and self.commit_requested else 0
            status(context,f"Added {len(d.objects)} | Removed {removed} | Restored {len(d.hidden)}" if d.live else f"Hold draft: {len(d.points)} points")
        cleanup(self)
        return {'FINISHED'}

    def cancel(self,context):
        cleanup(self)

    def modal(self,context,event):
        try: return self.handle(context,event)
        except Exception as exc:
            status(context,"Stopped | "+str(exc))
            cleanup(self)
            return {'FINISHED'}

    def handle(self,ctx,e):
        global DRAFT
        if ACTIVE is not self: return {'FINISHED'}
        d=self.data
        s=ctx.scene
        b=s.drone_brush
        p=s.formation_kit
        run={'RUNNING_MODAL'}
        passthrough={'PASS_THROUGH'}
        if s!=d.scene or s.frame_current!=d.frame or p.tool!='8' or ctx.area!=self.area or self.area.type!='VIEW_3D' or ctx.mode!='OBJECT' or ctx.screen.is_animation_playing:
            status(ctx,'Drawing stopped: frame, scene or tool changed')
            return self.stop(ctx,True)
        t=e.type
        press=e.value=='PRESS'
        if t=='TIMER':
            if getattr(e,"timer",self.timer)!=self.timer: return passthrough
            if self.request:
                t=self.request
                self.request=''
                press=True
            else:
                if d.pending:
                    error=d.tick()
                    if error:
                        status(ctx,error)
                        return self.stop(ctx,True)
                    self.area.tag_redraw()
                if self.finish_pending and not d.pending: return self.stop(ctx)
                if self.dirty and time.monotonic()-self.last_update>.09:
                    if not d.live: d.refresh(self.ghost)
                    self.dirty=False
                    self.last_update=time.monotonic()
                    self.area.tag_redraw()
                return run
        if self.finish_pending: return run
        if t in {'ESC','STOP'} and press:
            self.commit_requested=t=='STOP'
            if self.nodes: self.finish_path()
            return self.stop(ctx)
        if t=='GENERATE':
            if d.live: return run
            self.finish_path()
            msg=d.generate(ctx.window_manager)
            if msg:
                self.hint=msg
                status(ctx,msg)
                return run
            DRAFT=None
            cleanup(self)
            return {'FINISHED'}
        if t=='CLEAR':
            d.checkpoint()
            d.strokes=[]
            d.points=[]
            d.bad=[]
            if d.live: d.reconcile()
            self.nodes=[]
            self.ghost=None
            self.area.tag_redraw()
            return run
        if (t=='UNDO' or (t=='Z' and e.ctrl)) and press:
            if self.nodes:
                self.nodes.pop()
                if not d.live: d.refresh()
            else: d.back()
            self.ghost=None
            self.dirty=False
            self.area.tag_redraw()
            return run
        # Let Blender handle the native view pie, including click/drag keymaps.
        if t=='ACCENT_GRAVE' and not (e.ctrl or e.alt or e.shift or e.oskey):
            return passthrough
        if t in {'MIDDLEMOUSE','WHEELUPMOUSE','WHEELDOWNMOUSE','TRACKPADPAN','TRACKPADZOOM','NUMPAD_2','NUMPAD_4','NUMPAD_6','NUMPAD_8','NUMPAD_9','NUMPAD_1','NUMPAD_3','NUMPAD_7','NUMPAD_5','NUMPAD_PERIOD'}:
            return passthrough
        r=self.region
        x,y=e.mouse_x-r.x,e.mouse_y-r.y
        inside=0<=x<r.width and 0<=y<r.height
        if any(reg.type in {'UI','TOOLS','HEADER','TOOL_HEADER'} and reg.width>2 and reg.x<=e.mouse_x<reg.x+reg.width and reg.y<=e.mouse_y<reg.y+reg.height for reg in self.area.regions):
            inside=False
        if not inside and not (self.drag and e.value=='RELEASE'): return passthrough
        if not inside and self.drag:
            self.drag=False
            self.erasing=False
            self.ghost=None
            self.line=[]
            if not d.live: d.refresh()
            return run
        self.area.tag_redraw()
        if self.kind!=b.kind:
            self.finish_path()
            self.kind=b.kind
        if t=='F' and press:
            self.resize=(x,b.eraser)
            return run
        if self.resize:
            if t=='MOUSEMOVE': b.eraser=max(.05,self.resize[1]+(x-self.resize[0])*.025)
            if t=='LEFTMOUSE' and press: self.resize=None
            return run
        if t=='X' and press:
            b.mirror=not b.mirror
            return run
        if t in {'RET','NUMPAD_ENTER','C'} and press:
            self.finish_path(t=='C')
            return run
        if t=='BACK_SPACE' and press and self.nodes:
            self.nodes.pop()
            if not d.live: d.refresh()
            self.ghost=None
            return run
        if t not in {'LEFTMOUSE','RIGHTMOUSE','MOUSEMOVE'}: return run
        if not self.drag and not self.nodes:
            self.basis=drawing_basis(self.rv,b)
        q=project(r,self.rv,(x,y),self.basis)
        if q is None:
            self.hover=None
            self.hint='Plane is edge-on or behind the camera. Check Center or choose View.'
            if e.value=='RELEASE': self.drag=False
            return run
        self.hint=''
        anchor=self.nodes[-1][0] if self.nodes else self.line[0] if self.drag and self.line else None
        q=adjust(q,b,anchor,e.ctrl,e.shift,self.basis)
        self.hover=q
        if press and t in {'LEFTMOUSE','RIGHTMOUSE'}:
            self.drag=True
            self.erasing=t=='RIGHTMOUSE' or b.kind=='ERASER'
            self.line=[q]
            if self.erasing:
                d.checkpoint()
                d.erase_from=None
                d.erase(q,b.eraser)
            elif b.kind=='DOT':
                self.commit([q])
            elif b.kind in {'POLYLINE','BEZIER'}:
                self.nodes.append((q,q))
                self.preview([n[0] for n in self.nodes])
            elif b.kind=='FREEHAND' and d.live:
                d.checkpoint()
                self.live_last=None
                self.free_live(q)
            else: self.preview(self.line)
        elif t=='MOUSEMOVE':
            if self.drag and self.erasing:
                d.erase(q,b.eraser)
            elif self.nodes and b.kind in {'POLYLINE','BEZIER'}:
                if self.drag and b.kind=='BEZIER':
                    self.nodes[-1]=(self.nodes[-1][0],q)
                seq=self.nodes if self.drag else self.nodes+[(q,q)]
                self.preview(bezier(seq) if b.kind=='BEZIER' else [n[0] for n in seq])
            elif self.drag and b.kind=='LINE':
                self.preview([self.line[0],q])
            elif self.drag and b.kind=='FREEHAND':
                prev=Vector(self.line[-1])
                alpha=(1-b.stabilizer)*(1-.45*b.smooth if d.live else 1)
                pt=tuple(prev.lerp(Vector(q),alpha))
                if math.dist(pt,prev)>max(.001,p.gap*.025):
                    self.line.append(pt)
                    if d.live: self.free_live(pt)
                    else: self.preview(smooth(self.line,b.smooth))
        elif self.drag and e.value=='RELEASE':
            if self.erasing and d.live:
                d.erase(q,b.eraser)
                d.erase_from=None
                if d.undo and len(d.points)==len(d.undo[-1][1]) and d.hidden==d.undo[-1][3]:
                    d.undo.pop()
                    self.hint='No hit. Check Erase scope, plane depth and radius.'
            if not self.erasing:
                if b.kind=='LINE': self.commit([self.line[0],q])
                if b.kind=='FREEHAND':
                    if d.live: self.free_live(q)
                    else: self.commit(smooth(self.line+[q],b.smooth))
            self.drag=False
            self.erasing=False
            self.line=[]
        return run


class FORMATION_OT_brush_action(bpy.types.Operator):
    bl_idname='formation_fix.brush_action'
    bl_label='Drone Brush'
    bl_options={'UNDO'}
    action: EnumProperty(items=[(k,k.title(),'') for k in ('STOP','UNDO','CLEAR','GENERATE')])
    def invoke(self,context,event):
        if self.action=='STOP' and ACTIVE and ACTIVE.data.hidden:
            return context.window_manager.invoke_confirm(self,event,title="Delete existing drones?",message=f"Remove {len(ACTIVE.data.hidden)} drones from all frames?")
        p=context.scene.formation_kit
        c=folder(context.scene)
        if self.action=='GENERATE' and not p.append and c and len(c.all_objects)>p.target:
            return context.window_manager.invoke_confirm(self,event,title="Replace formation?",message="Excess drones will be deleted across all frames.")
        return self.execute(context)
    def execute(self,context):
        global DRAFT
        if ACTIVE:
            ACTIVE.request=self.action
            return {'FINISHED'}
        if not DRAFT or DRAFT.scene!=context.scene: return {'CANCELLED'}
        if self.action=='CLEAR':
            DRAFT=None
            status(context,'Draft cleared')
        elif self.action=='UNDO': DRAFT.back()
        elif self.action=='GENERATE':
            try: msg=validate(context) or DRAFT.generate(context.window_manager)
            except Exception as exc: msg=str(exc)
            if msg: status(context,msg)
            else: DRAFT=None
        return {'FINISHED'}

def panel(layout,context):
    s=context.scene
    p=s.formation_kit
    b=s.drone_brush
    d=ACTIVE.data if ACTIVE else DRAFT
    if d and d.scene!=s: d=None
    def locked():
        col=layout.column(align=True)
        col.enabled=not ACTIVE
        return col
    row=locked().row()
    row.enabled=not d
    row.prop(b,'mode',expand=True)
    layout.prop(b,'kind',text="Brush")
    col=locked()
    col.prop(b,'plane',text="Plane")
    if b.plane=='VIEW': col.prop(b,'brush_center',text='Center')
    else: col.prop(b,'depth',text="Depth "+'XYZ'[AXES[b.plane][2]])
    # Keep invalid session inputs accessible even when starting with the eraser.
    if b.kind!='ERASER' or (b.mode=='HOLD' and d) or p.target<1 or p.gap<.001 or (
            p.maximum and p.target>p.maximum and (p.append or b.mode=='LIVE')):
        col.prop(p,'target',text='Add limit' if b.mode=='LIVE' else ('Add count' if p.append else 'Target'))
        col.prop(p,'gap',text='Spacing (m)')
        col.prop(p,'radius',text='Radius')
        col.prop(p,'maximum',text='Max new')
        if b.mode=='HOLD': col.prop(p,'append',text='Append group')
        col.prop(p,'keyframe',text='Auto Keyframe')
        col.prop(b,'avoid',text='Prevent overlap')
        col.prop(b,'lock',text='Flight Area Lock')
    if b.kind=='FREEHAND':
        layout.prop(b,'stabilizer',text='Stabilizer')
        layout.prop(b,'smooth',text='Smooth')
    if b.kind!='ERASER': layout.prop(p,'color',text='Color')
    if b.kind=='ERASER' or (ACTIVE and d and d.hidden):
        layout.prop(b,'eraser',text='Eraser (m)')
    if b.mode=='LIVE':
        if b.kind=='ERASER' or b.scope!='SESSION': layout.prop(b,'scope',text='Erase')
        if b.scope=='SELECTED':
            layout.label(text=f"Selected at start: {len(d.selected)}" if d else "Select drones before starting")
        if b.scope!='SESSION' or (d and d.hidden):
            layout.label(text="Finish deletes across all frames",icon='ERROR')
            layout.label(text="Esc restores earlier drones")
        elif b.kind=='ERASER':
            layout.label(text="Only new drones this session")
    elif b.kind=='ERASER':
        layout.label(text="Draft only. Use Live for objects.")
    row=layout.row()
    if b.kind!='ERASER': row.prop(b,'mirror',text='Mirror')
    row.prop(b,'snap',text='Snap Grid')
    if b.kind!='ERASER' and b.mirror: layout.prop(b,'mirror_at',text='Mirror offset' if b.plane=='VIEW' else 'Mirror at '+'XYZ'[AXES[b.plane][0]])
    if b.snap: layout.prop(b,'grid',text='Grid (m)')
    def action(row,k,title):
        row.operator('formation_fix.brush_action',text=title).action=k
    if ACTIVE:
        action(layout,'STOP',(f'Finish • Delete {len(d.hidden)}' if d.hidden else 'Finish Live') if d.live else 'Pause Drawing')
    else:
        layout.operator('formation_fix.draw',text='Resume Drawing' if d else 'Start Drawing',icon='GREASEPENCIL')
    if d:
        row=layout.row(align=True)
        action(row,'UNDO','Undo Stroke')
        action(row,'CLEAR','Clear Session')
        n=len(d.points)
        layout.label(text=f"Placed {n} / {p.target}    Left {max(0,p.target-n)}")
        layout.progress(factor=min(1,n/max(1,p.target)),text='Live' if d.live else 'Hold')
        if d.live:
            layout.label(text=f"Created {len(d.objects)}   Queued {len(d.pending)}")
        else:
            col=layout.column()
            col.scale_y=1.25
            action(col,'GENERATE','Generate Drones')
    layout.label(text={'FREEHAND':'Drag to draw','LINE':'Drag  •  Shift = 45°','DOT':'Click to place a point','BEZIER':'Drag handles, Enter to finish','POLYLINE':'Click corners, C to close','ERASER':'Drag to erase, F for size'}[b.kind])
    layout.label(text='RMB erase   •   Ctrl Z undo')
    layout.label(text='Enter finish   •   Esc stop')

def register():
    for cls in (BrushSettings,FORMATION_OT_draw,FORMATION_OT_brush_action):
        bpy.utils.register_class(cls)
    bpy.types.Scene.drone_brush=bpy.props.PointerProperty(type=BrushSettings)
    bpy.app.handlers.load_pre.append(reset)
    bpy.app.handlers.undo_pre.append(reset)

def unregister():
    reset()
    for hooks in (bpy.app.handlers.load_pre,bpy.app.handlers.undo_pre):
        if reset in hooks: hooks.remove(reset)
    del bpy.types.Scene.drone_brush
    for cls in (FORMATION_OT_brush_action,FORMATION_OT_draw,BrushSettings):
        bpy.utils.unregister_class(cls)


