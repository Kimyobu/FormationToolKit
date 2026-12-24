"""Install a trusted Toolkit ZIP after Blender returns from the file selector."""
import ast
import os
from functools import lru_cache
import hashlib
import json
import subprocess
import time
import textwrap
import importlib
from pathlib import Path
import sys
import tempfile
import zipfile

import addon_utils
import bpy

MODULE = "formation_fix_rcsa"
if "version_key" not in globals() and __package__:
    from .release_client import version_key, validate_release



def unpack(path, destination, expected=None):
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
    if expected and tuple(info["version"]) != version_key(expected)[:3]:
        raise ValueError("Package version differs from release")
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



def config():
    return Path(bpy.utils.user_resource("CONFIG",path="formation_toolkit",create=True))


@lru_cache(maxsize=1)
def installed():
    module = sys.modules[MODULE]
    version = tuple(module.bl_info["version"])
    marker = Path(__file__).with_name(".release-tag")
    try:
        tag = marker.read_text(encoding="ascii").strip()
        if version_key(tag)[:3]==version:
            return tag
    except (OSError,ValueError):
        pass
    return "v"+".".join(map(str,version))


def sha(path):
    with Path(path).open("rb") as f:
        return hashlib.file_digest(f,"sha256").hexdigest()


def blocked(automatic=False):
    from . import brush, jobs
    ctx = bpy.context
    return bool(jobs.active or brush.ACTIVE or brush.DRAFT or
                any(w.screen and w.screen.is_animation_playing for w in ctx.window_manager.windows) or
                bpy.app.is_job_running("RENDER") or
                (automatic and (bpy.data.is_dirty or ctx.mode!="OBJECT")))


def install(path,expected=None,digest=None):
    current = Path(__file__).resolve().parent
    if current.name!=MODULE or not (current/"GroundView.exe").is_file():
        raise ValueError("Update a packaged installation, not a source checkout")
    if digest and sha(path)!=digest:
        raise ValueError("Package checksum changed")
    previous = config()/"previous.zip"
    with tempfile.TemporaryDirectory(prefix=".formation-update-",dir=current.parent) as folder:
        stage = Path(folder)
        staged = unpack(path,stage,expected)
        if expected:
            (staged/".release-tag").write_text(expected,encoding="ascii")
        backup = stage/"previous"
        # Keep one offline recovery package outside the add-on directory.
        with tempfile.TemporaryDirectory(dir=previous.parent) as tmp:
            snapshot = Path(tmp)/"snapshot.zip"
            with zipfile.ZipFile(snapshot,"w",zipfile.ZIP_STORED) as out:
                out.comment = installed().encode("ascii")
                for f in current.iterdir():
                    if f.is_file() and f.suffix in {".py",".png",".exe"}:
                        out.write(f,MODULE+"/"+f.name)
            snapshot.replace(previous)
        addon_utils.disable(MODULE,default_set=False)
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


def finish(path,expected=None,digest=None,automatic=False):
    try:
        if blocked(automatic):
            raise ValueError("Stop active work and try again")
        message = "Formation Toolkit " + install(path,expected,digest) + " enabled"
    except Exception as exc:
        message = f"Update failed: {exc}"
    print(message)
    wm = bpy.context.window_manager
    if hasattr(wm,"formation_status"):
        wm.formation_status = message
    redraw()
    if not bpy.app.background:
        wm.popup_menu(lambda menu,ctx:menu.layout.label(text=message),title="Formation Toolkit")


task = None
pending = None
latest = None
channel = None
checked_at = 0.0
network_trace = []
status = ""
notes = False
percent = 0.0
next_check = 0.0


def prefs(ctx):
    from . import language
    return language.settings(ctx)


def online():
    return bpy.app.online_access


def redraw():
    for window in bpy.context.window_manager.windows:
        for area in window.screen.areas:
            if area.type=="VIEW_3D": area.tag_redraw()


def available(ctx):
    return bool(latest and channel==prefs(ctx).channel and version_key(latest["tag"])>version_key(installed()))


def restore_cache(preference):
    global channel,next_check,latest,status,notes,checked_at
    channel = preference.channel
    next_check = 0.0
    latest = None
    status = ""
    notes = False
    cache = config()/("checked-"+channel+".json")
    try:
        data = json.loads(cache.read_text(encoding="utf8"))
        info = data["release"]
        if not all(isinstance(info[k],str) for k in ("tag","sha","notes")):
            return
        info = validate_release(info,channel)
        checked = float(data.get("checked",float(data["next"])-86400))
        age = time.time()-checked
        if not 0<=age<=86400: return
        checked_at = checked
        next_check = checked+int(preference.check_interval)*60
        latest = info
        status = "New update available" if available(bpy.context) else "Last check: up to date"
    except (OSError,KeyError,TypeError,ValueError):
        pass
    redraw()


def apply_pending():
    global pending
    path,tag,digest,auto,folder = pending
    pending = None
    try:
        if tag and digest and (not online() or not available(bpy.context) or
                (auto and not (prefs(bpy.context).auto_install and prefs(bpy.context).check_updates))):
            return
        finish(path,tag,digest,auto)
    finally:
        if folder: folder.cleanup()


def queue_zip(path,tag=None,digest=None,auto=False,folder=None):
    global pending
    if task or pending or blocked(auto): return False
    pending = (path,tag,digest,auto,folder)
    bpy.app.timers.register(apply_pending,first_interval=0.1)
    return True


def start(download=False,automatic=False):
    global task,channel,latest,status,percent,notes
    if task or pending: return
    if not online():
        status = "Enable Allow Online Access in Blender Preferences or use Update from ZIP."
        return
    if download and not available(bpy.context): return
    if download and not 0<=time.time()-checked_at<=86400:
        download=False
        latest=None
    if channel!=prefs(bpy.context).channel: latest=None
    channel = prefs(bpy.context).channel
    folder = tempfile.TemporaryDirectory(prefix="formation-fetch-")
    client = Path(__file__).with_name("release_client.py")
    if not client.exists(): client = Path(__file__)
    args = [str(Path(sys.prefix)/"bin"/"python.exe"),"-I",str(client),folder.name,channel]
    if download:
        (Path(folder.name)/"selected.json").write_text(json.dumps(latest),encoding="utf8")
        args.extend([latest["tag"],latest["sha"]])
    else:
        notes = False
        if latest and 0<=time.time()-checked_at<=86400:
            (Path(folder.name)/"prior.json").write_text(json.dumps(latest),encoding="utf8")
    try:
        child = subprocess.Popen(args,stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
    except OSError as exc:
        folder.cleanup()
        status = str(exc)
        return
    task = (child,folder,download,automatic,time.monotonic())
    status = "Downloading Toolkit with GroundView" if download else "Checking GitHub"
    percent = 0.0
    redraw()


def cancel(reason="Canceled"):
    global task,status
    if task:
        child,folder,*_ = task
        if child.poll() is None:
            # Stop the worker's curl child before removing its temporary ZIP.
            if os.name=="nt":
                kill=Path(os.environ.get("SystemRoot","C:/Windows"))/"System32"/"taskkill.exe"
                try:
                    subprocess.run([str(kill),"/PID",str(child.pid),"/T","/F"],timeout=2,
                        stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,
                        creationflags=subprocess.CREATE_NO_WINDOW)
                except (OSError,subprocess.TimeoutExpired):
                    pass
            if child.poll() is None: child.kill()
            child.wait()
        task = None
        folder.cleanup()
    status = reason
    redraw()


def poll():
    global latest,status,task,percent,next_check,checked_at
    child,folder,download,automatic,began = task
    ctx = bpy.context
    p = prefs(ctx)
    path = Path(folder.name)/"package.zip"
    if not online() or channel!=p.channel or (automatic and not p.check_updates):
        cancel()
        return
    if time.monotonic()-began>300:
        cancel("GitHub timed out. Try again later.")
        return
    if child.poll() is None:
        try:
            message=(path.parent/"progress.txt").read_text(encoding="utf8")
            if message and message!=status:
                status=message
                redraw()
        except OSError:
            pass
        if download and path.exists():
            percent = min(.99,path.stat().st_size/latest["size"])
            redraw()
        return
    task = None
    try:
        result = json.loads((path.parent/"result.json").read_text(encoding="utf8"))
        network_trace[:] = result.get("trace",[])
        if "error" in result:
            next_check = time.time()+900
            status = result["error"]
            if available(ctx): status += " Previous release details retained."
            return
        latest = result["release"]
        status = "New update available" if available(ctx) else "Up to date"
        if download:
            if available(ctx) and (not automatic or p.auto_install) and queue_zip(
                    path,latest["tag"],latest["sha"],automatic,folder):
                folder = None
                status = "Installing verified package"
            else:
                status = "Installation deferred. Finish active work and retry."
        else:
            checked_at = time.time()
            next_check = checked_at+int(p.check_interval)*60
            cache = config()/("checked-"+channel+".json")
            cache.write_text(json.dumps({"next":next_check,"checked":time.time(),"release":latest}),encoding="utf8")
            if automatic and p.auto_install and available(ctx):
                if blocked(True):
                    status="Update ready. Save your work and stop playback."
                    next_check=time.time()+900
                else:
                    start(True,True)
    finally:
        if folder: folder.cleanup()
        redraw()


def tick():
    global next_check,status
    try:
        if task:
            poll()
        elif not pending:
            p = prefs(bpy.context)
            if channel!=p.channel:
                restore_cache(p)
            if p.check_updates and online() and time.time()>=next_check:
                next_check = time.time()+900
                start(automatic=True)
    except Exception as exc:
        next_check = time.time()+900
        cancel("Update check failed: "+str(exc)[:120])
    return .2 if task else 1.0


def panel(layout,context):
    from . import language
    p = prefs(context)
    box = layout.box()
    box.label(text="Language",icon="WORLD")
    language.languages(box,p)
    box = layout.box()
    box.label(text="Updates",icon="FILE_REFRESH")
    box.label(text="Formation Toolkit  "+installed())
    box.label(text="Includes GroundView",icon="PACKAGE")
    row = box.column()
    row.enabled = not (task or pending)
    row.prop(p,"channel",text="Update Channel")
    row.prop(p,"check_updates",text="Automatic checks")
    if p.check_updates:
        row.prop(p,"check_interval",text="Check interval")
        row.prop(p,"auto_install",text="Auto Install")
    if not online():
        box.label(text="Blender online access disabled",icon="INFO")
    selected = latest and channel==p.channel
    if selected:
        box.label(text="GitHub  "+latest["tag"])
    if status and (not latest or selected):
        for line in textwrap.wrap(status,34):
            box.label(text=line)
    if network_trace:
        details,body=layout.panel("formation_network_trace",default_closed=True)
        details.label(text=layout.translate("Network Diagnostics") if hasattr(layout,"translate") else "Network Diagnostics",icon="INFO")
        if body:
            for message in network_trace:
                for line in textwrap.wrap(message,34): body.label(text=line)
    def button(parent,action,text,icon):
        parent.operator("formation_fix.github_update",text=text,icon=icon).action=action
    if task:
        if task[2]:
            box.progress(factor=percent,text=f"{percent:.0%}")
        button(box,"CANCEL","Cancel Download" if task[2] else "Cancel","CANCEL")
    elif not pending:
        net = box.column(align=True)
        net.enabled = online()
        button(net,"CHECK","Check for Updates","FILE_REFRESH")
        if available(context):
            button(net,"INSTALL","Download & Install","IMPORT")
        if selected:
            button(box,"NOTES","What's New","TRIA_DOWN" if notes else "TRIA_RIGHT")
            if notes:
                for line in latest["notes"].splitlines():
                    for part in textwrap.wrap(line,36): box.label(text=part)
        box.operator("formation_fix.update_zip",icon="FILE_FOLDER")
        if (config()/"previous.zip").exists():
            button(box,"ROLLBACK","Roll Back","LOOP_BACK")
    if context.window_manager.formation_status.startswith(("Formation Toolkit ","Update failed")):
        for line in textwrap.wrap(context.window_manager.formation_status,34):
            layout.label(text=line)


def register():
    global next_check
    next_check = 0.0
    if not bpy.app.background and not bpy.app.timers.is_registered(tick):
        bpy.app.timers.register(tick,first_interval=5,persistent=True)


def unregister():
    global pending
    for fn in ((tick,apply_pending) if pending else (tick,)):
        if bpy.app.timers.is_registered(fn): bpy.app.timers.unregister(fn)
    if task: cancel()
    if pending and pending[-1]: pending[-1].cleanup()
    pending = None
