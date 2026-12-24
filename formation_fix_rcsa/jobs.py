"""Cooperative Blender jobs. No background thread may read bpy."""
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import os

import bpy
import numpy as np

active = None


def run_sync(steps):
    while True:
        try:
            stage = next(steps)
            if stage[0].startswith("Solving"):
                time.sleep(.02)
        except StopIteration as end:
            return end.value


class CancelJob(bpy.types.Operator):
    bl_idname = "formation_fix.cancel"
    bl_label = "Cancel"

    def execute(self, context):
        if active:
            active.stopping = True
        return {'FINISHED'}


class Job:
    def begin(self, context, steps):
        global active
        if active or (context.screen and context.screen.is_animation_playing):
            self.report({'WARNING'}, "Stop playback or wait for the current job.")
            return {'CANCELLED'}
        self.started = time.monotonic()
        self.stopping = False
        self.stage = ("Preparing", 0)
        self.steps = steps
        self.scene = context.scene
        self.frame = (self.scene.frame_current, self.scene.frame_subframe)
        self.timer = context.window_manager.event_timer_add(.03, window=context.window)
        context.window_manager.modal_handler_add(self)
        active = self
        return {'RUNNING_MODAL'}

    def finish(self, context, message, success):
        global active
        try:
            self.steps.close()
        finally:
            active = None
            context.window_manager.event_timer_remove(self.timer)
            if not isinstance(self,Suggest) and self.bl_idname != "formation_fix.preview_game" and self.scene == context.scene and (self.bl_idname == "formation_fix.run" or not success or self.scene.formation_kit.keyframe):
                self.scene.frame_set(self.frame[0],subframe=self.frame[1])
            context.window_manager.formation_status = message
            for area in context.screen.areas:
                area.tag_redraw()
        return {'FINISHED'} if success else {'CANCELLED'}

    def cancel(self, context):
        self.finish(context,"Cancelled",False)

    def modal(self, context, event):
        if event.type == 'ESC' or self.stopping or context.scene != self.scene:
            return self.finish(context,"Cancelled",False)
        if event.type != 'TIMER':
            # Only the sidebar's Cancel control should edit state during a job.
            if event.type in {'MOUSEMOVE','INBETWEEN_MOUSEMOVE','MIDDLEMOUSE','WHEELUPMOUSE','WHEELDOWNMOUSE'}:
                return {'PASS_THROUGH'}
            if event.type == 'LEFTMOUSE' and context.area:
                for r in context.area.regions:
                    if r.type == 'UI' and r.x <= event.mouse_x < r.x+r.width and r.y <= event.mouse_y < r.y+r.height:
                        return {'PASS_THROUGH'}
            return {'RUNNING_MODAL'}
        if getattr(event, 'timer', self.timer) != self.timer:
            return {'PASS_THROUGH'}
        try:
            deadline = time.monotonic()+.012
            while time.monotonic()<deadline:
                self.stage = next(self.steps)
                if self.stage[0].startswith("Solving"):
                    break
        except StopIteration as result:
            message = result.value or context.window_manager.formation_status
            return self.finish(context,message,True)
        except Exception as exc:
            return self.finish(context,"Stopped | "+str(exc),False)
        if context.area:
            context.area.tag_redraw()
        return {'RUNNING_MODAL'}


def panel(layout):
    title, value = active.stage
    layout.label(text=active.bl_label + "  /  %.1f s" % (time.monotonic()-active.started))
    layout.progress(factor=value,text=title)
    layout.operator("formation_fix.cancel", icon="CANCEL")


def solve(scene, fixed, start, end, attempts, A, B, box, gap, fps, limit, restricted, options, colors, allow_extra):
    python = Path(sys.prefix)/"bin"/"python.exe"
    if not python.is_file():
        raise RuntimeError("Cannot find the Python bundled with Blender")
    static, moving = [], []
    for obj in fixed:
        ad = obj.animation_data
        if obj.parent or obj.constraints or (ad and (ad.drivers or ad.nla_tracks or ad.action)):
            moving.append(obj)
        else:
            static.append(tuple(obj.matrix_world.translation))
    static = np.asarray(static).reshape(-1,3)
    original = scene.frame_current, scene.frame_subframe
    with tempfile.TemporaryDirectory(prefix="formation-") as directory:
        folder = Path(directory)
        sampled = 0
        best=None
        low=attempts[0]
        for attempt,span in enumerate(attempts):
            if moving:
                count = 4*span+1
                # Extend the cache only when a retry needs additional frames.
                with (folder/"samples.raw").open("ab") as stream:
                    try:
                        for k in range(sampled,count):
                            scene.frame_set(start+k//4,subframe=(k%4)/4)
                            row = np.array([tuple(o.matrix_world.translation) for o in moving])
                            if not np.isfinite(row).all():
                                raise ValueError("Invalid neighboring drone coordinates")
                            row.tofile(stream)
                            yield f"Sampling {len(moving)} neighbors",.1+.15*k/count
                        sampled = count
                    finally:
                        scene.frame_set(original[0],subframe=original[1])
            np.savez(folder/"input.npz",A=A,B=B,static=static,moving=len(moving),
                     options=options,colors=colors,timing=[start,start+span,restricted],limits=[fps,limit,gap],
                     origin=box.origin,mat=box.mat,inv=box.inv,lo=box.lo,hi=box.hi)
            (folder/"retry").unlink(missing_ok=True)
            (folder/"progress").unlink(missing_ok=True)
            args = [str(python),"-E","-s","-B",str(Path(__file__).with_name("worker.py")),directory]
            with (folder/"log").open("w") as log:
                child = subprocess.Popen(args,stdout=log,stderr=log,creationflags=subprocess.CREATE_NO_WINDOW,
                                         env=dict(os.environ,OPENBLAS_NUM_THREADS="1"))
                try:
                    while child.poll() is None:
                        try:
                            iteration,total = map(int,(folder/"progress").read_text().split())
                        except (OSError,ValueError):
                            iteration,total = 0,200 if restricted else 180
                        yield (f"Solving {len(A)} drones · {span} frames · {iteration}/{total}",
                               .25+.45*iteration/total)
                finally:
                    if child.poll() is None:
                        child.kill()
                        child.wait()
            if child.returncode:
                raise RuntimeError((folder/"log").read_text(errors="replace").strip()[-240:])
            if not (folder/"retry").exists():
                with np.load(folder/"result.npz",allow_pickle=False) as data:
                    best=data["frames"].tolist(),data["P"],float(data["minimum"]),float(data["speed"])
            else:
                required=int((folder/"retry").read_text() or 0)
                if required and not allow_extra:
                    raise ValueError(f"Speed requires at least {required} frames. Have {span}.")
                low=max(span+1,required)
            if not allow_extra or attempt>=10: break
            if best:
                high=best[0][-1]-start
                if high<=low: break
                nxt=(low+high)//2
            else:
                nxt=low if required else max(low,round(span*1.25))
                if attempt>=5: break
            if max(scene.frame_end,end)+nxt-(end-start)>1048574: break
            attempts.append(nxt)
        return best


class Transaction:
    """Keep original actions untouched until successful completion."""
    def __init__(self):
        self.saved = []
        self.created = []
        self.mesh = None
        self.committed = False

    def edit(self, obj, keying=True):
        ad = obj.animation_data
        action = ad.action if ad else None
        slot = ad.action_slot_handle if ad and action else None
        props = {k:obj[k] for k in ("rcsa_uses_object_color","rcsa_light_base_color") if k in obj}
        if "rcsa_light_base_color" in props:
            props["rcsa_light_base_color"] = list(props["rcsa_light_base_color"])
        self.saved.append((obj,action,slot,ad is not None,tuple(obj.location),tuple(obj.scale),tuple(obj.color),props))
        if action and keying:
            copy = action.copy()
            copy.use_fake_user = False
            ad.action = copy
            ad.action_slot_handle = slot

    def __enter__(self):
        return self

    def __exit__(self, *error):
        if self.committed:
            obsolete = {row[1] for row in self.saved if row[1] and not row[1].users}
            if obsolete:
                bpy.data.batch_remove(ids=list(obsolete))
            return
        unused = []
        for obj,action,slot,had_ad,location,scale,color,props in reversed(self.saved):
            ad = obj.animation_data
            if ad and ad.action != action:
                if ad.action:
                    unused.append(ad.action)
                ad.action = action
                if slot is not None:
                    ad.action_slot_handle = slot
            if not had_ad and ad:
                obj.animation_data_clear()
            obj.location, obj.scale, obj.color = location,scale,color
            for key in ("rcsa_uses_object_color","rcsa_light_base_color"):
                if key in props:
                    obj[key] = props[key]
                elif key in obj:
                    del obj[key]
        for obj in self.created:
            if obj.animation_data and obj.animation_data.action:
                unused.append(obj.animation_data.action)
        if self.created:
            bpy.data.batch_remove(ids=self.created)
        if self.mesh and not self.mesh.users:
            bpy.data.meshes.remove(self.mesh)
        orphaned = [action for action in unused if not action.users]
        if orphaned:
            bpy.data.batch_remove(ids=orphaned)


# A proposal is a settings-only patch. Never retain Blender object references.
proposal=None


class Trial:
    def __init__(self, settings, changes):
        self.settings=settings
        self.changes=changes

    def __getattr__(self,name):
        return self.changes[name] if name in self.changes else getattr(self.settings,name)


def fingerprint(scene):
    from . import signature,selection
    p=scene.formation_kit
    def freeze(group):
        return tuple((key,repr(tuple(value) if getattr(group.bl_rna.properties[key],"is_array",False) else value))
                     for key in group.bl_rna.properties.keys() if key!="rna_type"
                     for value in [getattr(group,key)])
    objects=selection.members(scene)
    active_obj=bpy.context.view_layer.objects.active
    return (scene.session_uid,scene.frame_current,scene.frame_subframe,freeze(p),
            freeze(scene.drone_brush) if p.tool=="8" else None,
            (scene.rcsa_light_start_frame,scene.rcsa_light_end_frame,tuple(scene.rcsa_color_1),tuple(scene.rcsa_color_2),selection.gradient_signature(scene) if p.fx_gradient else None) if p.tool=="11" else None,
            p.source.as_string() if p.source else None,
            active_obj.session_uid if active_obj else None,
            bpy.context.window_manager.formation_light,signature(scene,objects),
            tuple((o.session_uid,o.get(selection.GROUP)) for o in objects))


def motion_options(scene,objects,p):
    from . import selection
    changes={}
    span=p.anim_end-p.anim_start
    if span<8: return {}, "Need at least 8 frames. Start and End kept."
    if span<8*p.motion_cycles:
        changes["motion_cycles"]=span//8
    # Test the exact amplitude that will be entered, without hidden scaling.
    def test(amp):
        info={}
        trial=Trial(p,dict(changes,motion_amp=amp,motion_limit=False))
        report=yield from selection.motion(scene,objects,trial,True,info)
        return report,info
    report,info=yield from test(p.motion_amp)
    if report.startswith("Preview"): return changes,report
    if "raw" not in info: return {},report
    cap=min(p.motion_amp,scene.rcsa_safety_vel_xyz*.994*p.motion_amp/info["raw"])
    lo,hi=0.,cap
    best=None
    for attempt in range(10):
        amp=float(np.float32(hi if not attempt else (lo+hi)/2))
        if amp<.001: break
        check,_=yield from test(amp)
        if check.startswith("Preview"):
            best=check
            lo=amp
            if not attempt: break
        else:
            hi=amp
    if best:
        changes["motion_amp"]=lo
        warning="Small motion. Check visibility. | " if lo<cap*.25 else ""
        return changes,warning+best
    return {},"No usable amplitude on the selected axis. Check initial spacing or neighbors. | "+report


def pose_options(scene,p):
    from . import formation
    from types import SimpleNamespace
    minimum=float(np.float32(scene.rcsa_safety_prox_dist+.001))
    result=""
    for gap in dict.fromkeys([p.gap,minimum]+[float(np.float32(minimum*f)) for f in (1.05,1.1,1.25,1.5,2)]):
        info={}
        out=SimpleNamespace(formation_status="")
        changes={}
        if gap!=p.gap: changes["gap"]=gap
        yield from formation(Trial(p,changes),True,out,probe=info)
        result=out.formation_status
        if info.get("valid") and (not gap or gap>=scene.rcsa_safety_prox_dist):
            return changes,"Pose only. Keep source and count. | "+result
        if "Fixed source" in result or "MAX_NEW" in result: break
    return {},"No tested spacing fits. Check source, area and other groups. | "+result


def fix_options(scene,p):
    from . import fix_steps
    light=bpy.context.window_manager.formation_light
    changes={}
    for _ in range(6):
        trial=Trial(p,changes)
        probe={}
        try:
            report=yield from fix_steps(True,light,trial=trial,probe=probe)
        except ValueError as exc:
            report=str(exc)
        if "duration" in probe:
            if probe["extended"]:
                changes.update(fix_keep_frames=False,smart_timing=True,fix_duration=probe["duration"])
            return changes,report
        if "Enable Repair Precision" in report and not trial.repair_precision:
            changes["repair_precision"]=True
        elif "Speed requires" in report or "No valid path" in report:
            if not trial.optimize_assignment:
                changes["optimize_assignment"]=True
            elif trial.avoidance!="AUTO":
                changes["avoidance"]="AUTO"
            elif trial.fix_keep_frames:
                changes["fix_keep_frames"]=False
            elif trial.fix_duration:
                changes["fix_duration"]=0
            else: break
        elif "Requested duration" in report and trial.fix_duration:
            changes["fix_duration"]=0
        else: break
    return {},report


def light_options(scene,objects,p):
    from .selection import GROUP,fade
    groups=[g for g in "ABC" if any(o.get(GROUP)==g for o in objects)]
    if len(groups)<2:
        if len(objects)<2: return {},"Need at least two drones"
        count=min(len(objects)-1,max(1,p.anim_count))
        return ({"anim_count":count} if count!=p.anim_count else {}),"Split or assign two groups first"
    source=p.anim_from if p.anim_from in groups else groups[0]
    rest=[g for g in groups if g!=source]
    target=p.anim_to if p.anim_to in rest else rest[0]
    changes=dict(anim_from=source,anim_to=target)
    start=p.anim_start
    end=p.anim_end if p.anim_end>start else start+max(1,round(scene.render.fps/scene.render.fps_base))
    from .timeline import curves
    interior=[k.co.x for o in objects if o.get(GROUP) in (source,target)
              for f in curves(o) if f.data_path=="color" for k in f.keyframe_points
              if start<k.co.x<end]
    if interior: end=int(np.ceil(min(interior)))-1
    if not start<end<=1048574: return {},"No free LED interval from Start"
    changes["anim_end"]=end
    yield from fade(scene,objects,start,end,source,target,check_only=True)
    return changes,"LED only. Keep Start and protect interior keys. Endpoints will be replaced on Generate."


def field(scene,key):
    if key.startswith("brush_"): return scene.drone_brush,key[6:]
    return scene.formation_kit,key


def find_settings(scene):
    global proposal
    from . import selection
    proposal=None
    p=scene.formation_kit
    stamp=fingerprint(scene)
    ds=selection.members(scene)
    yield "Testing settings",.01
    if p.tool=="9":
        patch,detail=yield from motion_options(scene,ds,p)
    elif p.tool=="7":
        patch,detail=yield from fix_options(scene,p)
    elif p.tool=="11":
        detail=yield from selection.light_bake(scene,p,True)
        n=scene.rcsa_light_end_frame-scene.rcsa_light_start_frame
        patch={"fx_cycles":min(p.fx_cycles,max(1,n//8)),"fx_fade":min(p.fx_fade,n//2)}
        if not p.fx_gradient and p.fx_kind!="RAINBOW" and tuple(scene.rcsa_color_1[:3])==tuple(scene.rcsa_color_2[:3]):
            detail+=" | Choose distinct colors for visible contrast"
    elif p.tool=="10":
        patch,detail=yield from light_options(scene,ds,p)
    elif p.tool=="8":
        b=scene.drone_brush
        patch={"brush_avoid":True,"brush_lock":True,"gap":max(p.gap,float(np.float32(scene.rcsa_safety_prox_dist+.001)))}
        detail="Brush defaults only. Check the actual stroke separately."
    else:
        patch,detail=yield from pose_options(scene,p)
    if stamp!=fingerprint(scene): return "Scene changed. Find again."
    changes={}
    lines=[]
    names={"gap":"Min distance (m)","anim_count":"A count","anim_from":"From","anim_to":"To",
           "anim_end":"End","brush_lock":"Flight Area Lock","brush_avoid":"Prevent overlap",
           "motion_axis":"Move Axis"}
    for name,new in patch.items():
        group,key=field(scene,name)
        old=getattr(group,key)
        if old==new: continue
        changes[name]=new
        fmt=lambda v: f"{v:.7g}" if isinstance(v,float) else str(v)
        lines.append(f"{names.get(name,group.bl_rna.properties[key].name or key)}: {fmt(old)} -> {fmt(new)}")
    if not changes: return "No input changes suggested | "+detail
    message="Suggestion | "+" | ".join(lines)+" | "+detail
    proposal=(stamp,changes,message,p.tool)
    return message


class Suggest(Job,bpy.types.Operator):
    bl_idname="formation_fix.suggest"
    bl_label="Find Suggestion"
    apply_inputs: bpy.props.BoolProperty(default=False,options={'SKIP_SAVE'})

    def execute(self,context):
        global proposal
        scene=context.scene
        wm=context.window_manager
        if active or context.mode!="OBJECT": return {'CANCELLED'}
        try:
            if self.apply_inputs:
                if not proposal or proposal[0]!=fingerprint(scene) or wm.formation_status!=proposal[2]:
                    proposal=None
                    wm.formation_status="Inputs or scene changed. Find again."
                    return {'CANCELLED'}
                for name,value in proposal[1].items():
                    group,key=field(scene,name)
                    setattr(group,key,value)
                from . import clear_preview
                clear_preview()
                proposal=None
                wm.formation_status="Inputs updated only. Preview before applying."
            elif bpy.app.background:
                wm.formation_status=run_sync(find_settings(scene))
            else:
                return self.begin(context,find_settings(scene))
        except Exception as exc:
            proposal=None
            wm.formation_status="No suggestion | "+str(exc)
            return {'CANCELLED'}
        return {'FINISHED'}
