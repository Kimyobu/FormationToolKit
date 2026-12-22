"""Package the add-on with a standalone Windows GroundView build."""
from pathlib import Path
import sys
import zipfile

root = Path(__file__).resolve().parent
addon = root / "formation_fix_rcsa"
viewer = Path(sys.argv[1]).resolve(strict=True)
output = root / "FormationToolkit_4.2.6_beta7_Windows_x64.zip"
with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED, compresslevel=4) as archive:
    for source in sorted(addon.iterdir()):
        if source.suffix in {".py", ".png"}:
            archive.write(source, source.relative_to(root))
    archive.write(viewer, "formation_fix_rcsa/GroundView.exe")
print(output)
