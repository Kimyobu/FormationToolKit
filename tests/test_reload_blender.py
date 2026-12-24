"""Run in a disposable Blender profile after packaging the Windows ZIP."""
import importlib
import os
from pathlib import Path
import sys
import types

import addon_utils
import bpy

name = "formation_fix_rcsa"
path = Path("FormationToolkit_4.2.14_Windows_x64.zip").resolve(strict=True)
profile = Path(os.environ["BLENDER_USER_SCRIPTS"]).resolve()
assert "testmotions" in profile.name or "testmotions" in profile.parent.name
assert Path(bpy.utils.user_resource("SCRIPTS")).resolve() == profile
bpy.ops.preferences.addon_install(filepath=str(path), overwrite=True)
kit = addon_utils.enable(name, default_set=True)
assert kit and kit.selection.MOTIONS and kit.bl_info["version"] == (4, 2, 14)
assert Path(kit.__file__).is_relative_to(profile)
print("PASS clean installation")
sibling = types.ModuleType(name + "_other.selection")
sys.modules[sibling.__name__] = sibling
for child in ("selection", "jobs", "timeline", "updater", "brush", "boundary", "spatial"):
    addon_utils.disable(name, default_set=True)
    stale = types.ModuleType(name + "." + child)
    sys.modules[stale.__name__] = stale
    setattr(kit, child, stale)
    kit.language = types.ModuleType(name + ".legacy_alias")
    importlib.reload(kit)
    assert sys.modules[stale.__name__] is not stale
    assert kit.language is kit.selection
    assert sys.modules[sibling.__name__] is sibling
    kit = addon_utils.enable(name, default_set=True)
    assert kit and kit.selection.MOTIONS
    print("PASS reload", child)
del sys.modules[sibling.__name__]
