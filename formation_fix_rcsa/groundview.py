"""Run in Blender's Text Editor to export the active scene to GroundView."""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from tempfile import NamedTemporaryFile

import bpy

from mathutils import Vector

PROJECT = Path(__file__).resolve().parent


def setting(scene, name):
    if hasattr(scene, name) and scene.is_property_set(name):
        return getattr(scene, name, scene.get(name))
    return scene.get(name)


def register_import_properties():
    # Blender 5 stores RNA properties separately from custom properties.
    for name, target in (("rcsa_drones_collection", bpy.types.Collection),
                         ("rcsa_safety_boundary_object", bpy.types.Object)):
        if not hasattr(bpy.types.Scene, name):
            setattr(bpy.types.Scene, name, bpy.props.PointerProperty(type=target))
    for name in ("rcsa_safety_area_x", "rcsa_safety_area_y", "rcsa_safety_alt_max"):
        if not hasattr(bpy.types.Scene, name):
            setattr(bpy.types.Scene, name, bpy.props.FloatProperty(default=50.0))



def flight_area(scene):
    boundary = setting(scene, "rcsa_safety_boundary_object") or scene.objects.get("Area_Flight")
    if boundary:
        corners = list(boundary.bound_box)
        low = Vector(list(map(min, zip(*corners))))
        high = Vector(list(map(max, zip(*corners))))
        center = (low + high) / 2
        center.z = low.z
        matrix = boundary.matrix_world
        size = [extent * axis.length for extent, axis in zip(high-low, matrix.to_3x3().col)]
        if min(size) <= 0:
            raise ValueError("Flight Boundary has zero extent")
        return size, matrix @ center, matrix.to_3x3().normalized().inverted()
    names = ("rcsa_safety_area_x", "rcsa_safety_area_y", "rcsa_safety_alt_max")
    values = [setting(scene, key) for key in names]
    if any(v is not None for v in values) or setting(scene, "rcsa_drones_collection"):
        return [2 * (v if v is not None else 50) for v in values], Vector(), None
    return None, Vector(), None


def get_drones(scene: bpy.types.Scene) -> list[bpy.types.Object]:
    collections = list(scene.collection.children_recursive)
    group = setting(scene, "rcsa_drones_collection")
    if group not in collections:
        group = next((c for c in collections if c.name == "Drones"), None)
    objects = group.all_objects if group else scene.objects
    boundary = setting(scene, "rcsa_safety_boundary_object") or scene.objects.get("Area_Flight")
    meshes = [o for o in objects if o.type == "MESH" and o != boundary]
    marked = [o for o in meshes if getattr(getattr(o, "rcsa", None), "is_drone", False)]
    if marked:
        meshes = marked
    elif group is None:
        meshes = [o for o in meshes if re.fullmatch(r"Drone[ _]?\d+", o.name, re.I)]
    if not meshes:
        raise ValueError("No drones found. Check the Drones collection in the active scene.")

    def order(obj: bpy.types.Object) -> tuple[int, str]:
        number = re.search(r"\d+", obj.name)
        return (int(number.group()) if number else -1, obj.name)

    return sorted(meshes, key=order)


def led_color(obj: bpy.types.Object, frame: int) -> tuple[float, ...]:
    if obj.get("rcsa_uses_object_color", False):
        return tuple(obj.color[:3])
    addon = sys.modules.get("RCSA_UI_Design_V1")
    if getattr(getattr(obj, "rcsa", None), "is_drone", False) and hasattr(addon, "rcsa_get_evaluated_color"):
        return tuple(addon.rcsa_get_evaluated_color(obj, frame)[:3])
    material = obj.active_material
    if material and material.node_tree:
        for node in material.node_tree.nodes:
            if node.type == "EMISSION":
                socket = node.inputs[0]
                if not socket.is_linked:
                    return tuple(socket.default_value[:3])
                source = socket.links[0].from_node
                if source.type == "RGB":
                    return tuple(source.outputs[0].default_value[:3])
    return tuple(obj.color[:3])


def export_show(scene: bpy.types.Scene, path: Path) -> None:
    for _ in export_steps(scene, path):
        pass


def export_steps(scene, path):
    """Yield between evaluated frames so the Blender modal timer can service input."""
    drones = get_drones(scene)
    first, last = scene.frame_start, scene.frame_end
    original, subframe = scene.frame_current, scene.frame_subframe
    header = {"fps": scene.render.fps / scene.render.fps_base,
              "ids": [obj.name for obj in drones]}
    size, origin, axes = flight_area(scene)
    if size:
        header["flight_area"] = size
    temp = NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False)
    temporary_path = Path(temp.name)
    try:
        with temp:
            temp.write(json.dumps(header)[:-1] + ', "frames":[\n')
            for frame in range(first, last + 1):
                scene.frame_set(frame)
                graph = bpy.context.evaluated_depsgraph_get()
                row = []
                for drone in drones:
                    obj = drone.evaluated_get(graph)
                    position = obj.matrix_world.translation - origin
                    if axes is not None:
                        position = axes @ position
                    row.append([*position, *led_color(obj, frame)])
                if frame != first:
                    temp.write(",\n")
                temp.write(json.dumps(row, allow_nan=False, separators=(",", ":")))
                done = frame - first + 1
                total = last - first + 1
                yield f"Exporting {done}/{total} frames ({done/total:.0%})", done / total
            temp.write("]}\n")
        temporary_path.replace(path)
    finally:
        temporary_path.unlink(missing_ok=True)
        scene.frame_set(original, subframe=subframe)

# Isolate Windows executable startup latency from Blender's UI.
LAUNCHER = """
from pathlib import Path
import subprocess, sys
exe, preview = map(Path, sys.argv[1:])
game = subprocess.Popen([str(exe), "--", "--preview", str(preview)], cwd=exe.parent)
try:
    preview.with_suffix(".started").touch()
finally:
    game.wait()
"""
