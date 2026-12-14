"""Build a transitional updater from a trusted 3.7.0 bundled release."""
from zipfile import ZipFile, ZIP_DEFLATED
from pathlib import Path
import sys

source=Path(sys.argv[1])
output=source.with_name("FormationToolkit_3.7.1_Bridge_Windows_x64.zip")
with ZipFile(source) as old, ZipFile(output,"w",ZIP_DEFLATED,compresslevel=4) as new:
    for name in old.namelist():
        data=old.read(name)
        if name.endswith("/__init__.py"):
            assert b'"version": (3, 7, 0)' in data
            data=data.replace(b"(3, 7, 0)",b"(3, 7, 1)").replace(b"Toolkit  3.7",b"Toolkit  3.7.1")
        if name.endswith("/updater.py"):
            data=Path(__file__).with_name("formation_fix_rcsa").joinpath("updater.py").read_bytes()
        new.writestr(name,data)
print(output)
