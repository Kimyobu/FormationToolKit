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
            if self.scene == context.scene and (self.bl_idname == "formation_fix.run" or not success or self.scene.formation_kit.keyframe):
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
