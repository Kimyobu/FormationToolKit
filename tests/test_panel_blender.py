"""Exercise the localized UI, directional effects and conditional fields in Blender."""
from pathlib import Path
import sys
from types import SimpleNamespace

import bpy
import addon_utils
import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import formation_fix_rcsa as kit
kit.register()
rcsa=addon_utils.enable("RCSA_UI_Design_V1")
context=bpy.context
scene=context.scene
p=scene.formation_kit
b=scene.drone_brush
lang=kit.language.settings(context)
view=scene.formation_display
assert p.radius==1 and p.fx_palette and p.repair_precision and b.mode=="LIVE"
assert p.fx_axis=="X"
view.doc_radius=1.5
view.doc_center=(4,5,6)
view.doc_grid_step=2
view.THTH_brush_plane="YZ"
view.THEN_plane="XY"
assert b.plane=="YZ" and p.plane=="XY" and b.grid==2
assert p.radius==1.5 and tuple(p.center)==(4,5,6)
assert view.doc_radius==1.5 and tuple(view.doc_center)==(4,5,6)
for ui in ("TH","EN"):
    for doc in ("TH","EN"):
        lang.ui_lang=ui
        lang.doc_lang=doc
        which=ui+doc+"_fx_axis"
        if ui+doc!="ENEN":
            setattr(view,which,"Z")
            assert p.fx_axis=="Z"
            p.fx_axis="X"
            assert getattr(view,which)=="X"
        tip=kit.selection.AnimationTool.description(context,SimpleNamespace(action="CHECK_FX"))
        assert ("ตรวจ" in tip)==(doc=="TH"),tip
for obj in (p,b):
    for prop in obj.bl_rna.properties:
        if prop.identifier!="rna_type": assert prop.description,prop.identifier


class Recorder:
    def __init__(self):
        self.keys=set()
    def prop(self,obj,key,**kw):
        self.keys.add(key)
    def operator(self,*a,**kw):
        return SimpleNamespace()
    def __getattr__(self,key):
        return lambda *a,**kw:self


def fields(draw):
    layout=Recorder()
    draw(layout,context)
    return layout.keys


p.tool="11"
points=np.array([[0.,1.,2.],[2.,1.,1.],[3.,4.,0.],[0.,0.,1.]])
colors=np.array([[0.,0.,0.],[1.,1.,1.]])
for kind in kit.selection.LIGHTS.split():
    p.fx_kind=kind
    keys=fields(kit.selection.light_panel)
    directional=kind in {"COMET","RAINBOW","AURORA"}
    assert ("fx_axis" in keys)==directional
    assert ("rcsa_color_1" in keys)==(kind!="RAINBOW")
    assert ("fx_seed" in keys)==(kind=="TWINKLE")
    samples=[]
    for axis in "XYZ":
        p.fx_axis=axis
        samples.append(kit.selection.light_values(points,p,21,colors))
    assert all(np.isfinite(a).all() for a in samples)
    assert all(np.allclose(samples[0],a)!=directional for a in samples[1:]),kind


def controls():
    return fields(lambda row,ctx:kit.draw_tools(row,p,ctx))


p.tool="4"
p.shape="CUBE"
assert not {"plane","turns","sides","size"} & controls()
p.gap=0
p.shape="STAR"
assert {"size","plane","sides"} <= controls()
p.tool="5"
p.target=0
p.model_mode="VERTS"
assert "count" not in controls()
p.model_mode="SURFACE"
assert "count" in controls()
p.tool="8"
b.kind="LINE"
assert not {"eraser","stabilizer","smooth","scope"} & fields(kit.brush.panel)
b.kind="ERASER"
assert {"eraser","scope"} <= fields(kit.brush.panel)
view.THTH_rcsa_light_start_frame=13
assert scene.rcsa_light_start_frame==13
view.THEN_formation_light="KEEP"
assert context.window_manager.formation_light=="KEEP"
p.tool="2"
p.paths="[[(0,0,0),(1,1,1)]]"
assert "plane" not in controls()
p.paths="[[(0,0),(1,1)]]"
assert "plane" in controls()
p.tool="1"
p.text="T"
p.palette="ignored for plain text"
kit.jobs.run_sync(kit.formation(p,True,context.window_manager))
assert "Stopped" not in context.window_manager.formation_status
kit.unregister()
print("PASS localized inputs, hover descriptions, directional effects and conditional options")
