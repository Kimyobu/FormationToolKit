"""Package the add-on with a standalone Windows GroundView build."""
from pathlib import Path
import hashlib
import json
import sys
import zipfile

root = Path(__file__).resolve().parent
addon = root / "formation_fix_rcsa"
viewer = Path(sys.argv[1]).resolve(strict=True)
output = root / "FormationToolkit_4.2.14_Windows_x64.zip"


def packaged_source(source):
    # Beta 7 and earlier accept a fixed set of module names. Bundle the panel
    # helpers with selection.py for these installations, keeping source modular.
    code = source.read_text(encoding="utf-8")
    if source.name == "updater.py":
        # Keep the file list compatible with already-installed ZIP updaters.
        code = (addon / "release_client.py").read_text(encoding="utf-8") + "\n" + code
    elif source.name == "selection.py":
        code += "\n\n" + (addon / "language.py").read_text(encoding="utf-8")
    elif source.name == "__init__.py":
        marker = "from . import brush, language"
        if code.count(marker) != 1:
            raise ValueError("Expected one language import for the Beta 7 package layout")
        code = code.replace(marker, "from . import brush, selection as language")
    compile(code, source.name, "exec")
    return code


with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED, compresslevel=4) as archive:
    for source in sorted(addon.iterdir()):
        if source.suffix == ".py" and source.name not in {"language.py","release_client.py"}:
            archive.writestr(str(source.relative_to(root).as_posix()), packaged_source(source))
        elif source.suffix == ".png":
            archive.write(source, source.relative_to(root))
    archive.write(viewer, "formation_fix_rcsa/GroundView.exe")
tag = "v" + output.name.split("_")[1]
manifest = output.with_name("FormationToolkit-update.json")
with output.open("rb") as stream:
    digest = hashlib.file_digest(stream,"sha256").hexdigest()
base = "https://github.com/Kimyobu/FormationToolKit/releases"
manifest.write_text(json.dumps({
    "tag": tag, "url": f"{base}/download/{tag}/{output.name}",
    "size": output.stat().st_size, "sha": digest, "notes": f"{base}/tag/{tag}"
}, indent=2), encoding="utf8")
print(output, manifest, sep="\n")
