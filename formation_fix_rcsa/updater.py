"""Install a trusted Toolkit ZIP after Blender returns from the file selector."""
import ast
import importlib
from pathlib import Path
import sys
import tempfile
import zipfile

import addon_utils
import bpy

MODULE = "formation_fix_rcsa"


def unpack(path, destination):
    with zipfile.ZipFile(path) as package:
        allowed = {"__init__.py", "brush.py", "groundview.py", "selection.py", "timeline.py",
                   "updater.py", "jobs.py", "worker.py", "spatial.py", "boundary.py",
                   "Example_Arrow.png", "Example_Dots.png", "GroundView.exe"}
        entries = package.infolist()
        if len(entries) > 16 or sum(item.file_size for item in entries) > 300 * 1024**2:
            raise ValueError("Toolkit archive exceeds the package limits")
        seen = set()
        for entry in entries:
            if entry.is_dir():
                continue
            folder, _, name = entry.filename.partition("/")
            if folder != MODULE or not name or "/" in name or "\\" in name or ":" in name:
                raise ValueError("Choose the Formation Toolkit release ZIP")
            if name not in allowed or name in seen:
                raise ValueError(f"Unexpected file: {name}")
            seen.add(name)
            if name != "GroundView.exe" and entry.file_size > 8 * 1024**2:
                raise ValueError(f"File exceeds the Toolkit size limit: {name}")
            package.extract(entry, destination)
    staged = destination / MODULE
    source = staged / "__init__.py"
    tree = ast.parse(source.read_text(encoding="utf-8-sig"))
    info = next((ast.literal_eval(n.value) for n in tree.body if isinstance(n, ast.Assign)
                 and any(isinstance(t, ast.Name) and t.id == "bl_info" for t in n.targets)), {})
    if info.get("name") != "RCSA Formation Toolkit" or not info.get("version"):
        raise ValueError("Invalid Formation Toolkit package")
    if tuple(info.get("blender", ())) > bpy.app.version:
        raise ValueError("This release needs a newer Blender version")
    for filename in ("brush.py", "selection.py", "timeline.py", "groundview.py", "GroundView.exe",
                     "jobs.py", "boundary.py", "worker.py", "spatial.py", "updater.py"):
        if not (staged / filename).is_file():
            raise ValueError(f"Incomplete Toolkit ZIP: missing {filename}")
    for script in staged.glob("*.py"):
        compile(script.read_bytes(), str(script), "exec")
    return staged


def reload_toolkit():
    for key in list(sys.modules):
        if key == MODULE or key.startswith(MODULE + "."):
            del sys.modules[key]
    importlib.invalidate_caches()
    addon_utils.addons_fake_modules.pop(MODULE, None)
    addon_utils.modules_refresh()
    module = addon_utils.enable(MODULE, default_set=False)
    if module is None:
        raise RuntimeError("Blender could not enable Formation Toolkit")
    return ".".join(map(str, module.bl_info["version"]))


def install(path):
    current = Path(__file__).resolve().parent
    with tempfile.TemporaryDirectory(prefix=".formation-update-", dir=current.parent) as folder:
        staged = unpack(path, Path(folder))
        backup = Path(folder) / "previous"
        addon_utils.disable(MODULE, default_set=False)
        try:
            current.rename(backup)
            staged.rename(current)
            return reload_toolkit()
        except Exception:
            if backup.exists():
                if current.exists():
                    current.rename(staged)
                backup.rename(current)
            reload_toolkit()
            raise


def finish(path):
    try:
        message = "Formation Toolkit " + install(path) + " enabled"
    except Exception as exc:
        message = f"Update failed: {exc}"
    print(message)
    wm = bpy.context.window_manager
    if hasattr(wm, "formation_status"):
        wm.formation_status = message
    for window in wm.windows:
        for area in window.screen.areas:
            area.tag_redraw()
    if not bpy.app.background:
        wm.popup_menu(lambda menu, ctx: menu.layout.label(text=message), title="Formation Toolkit")
