"""Check syntax and exercise ZIP rejection without running the add-on."""
import runpy
import sys
from unittest.mock import patch
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

root = Path(__file__).parent / "formation_fix_rcsa"
for script in root.glob("*.py"):
    compile(script.read_bytes(), str(script), "exec")
with patch.dict(sys.modules, {"addon_utils": object(), "bpy": object()}):
    unpack = runpy.run_path(str(root / "updater.py"))["unpack"]
with TemporaryDirectory() as folder:
    directory = Path(folder)
    for name in ("../unexpected.py", "extra.exe", "other.py"):
        path = directory / "test.zip"
        with ZipFile(path, "w") as package:
            package.writestr(root.name + "/" + name, b"")
        try:
            unpack(path, directory)
        except ValueError:
            continue
        raise AssertionError(name)
print("Python syntax and ZIP rejection passed")
