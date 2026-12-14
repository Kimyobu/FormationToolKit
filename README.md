# Formation Toolkit 4.0.1

For an upgrade from 3.7.0, use Install from Disk with the 4.0.1 ZIP and restart Blender, or run Update from ZIP twice, first with the 3.7.1 bridge and then with 4.0.1. Build the bridge with python bridge.py followed by the path to the trusted 3.7.0 release ZIP. The legacy updater rejects the new worker modules. Save a backup before updating.

Selected Drones > Keep Original Center (default on) places the new formation at the mean world XYZ of the selected drones on the current frame. This translates even a World coordinates model. Disable it for absolute placement. If the centered shape exceeds the flight area, Apply stops without moving the group.

Apply uses shared meshes and cooperative batches. Fix Timeline runs its solver with the bundled Windows Python. Use Cancel or Esc to stop a job. Keep the scene unchanged while a job is active. Apply reports endpoint spacing warnings and does not validate paths. Fix Timeline checks the active segment only. Moving neighbors are sampled every quarter frame. This simulation does not certify a real flight. See [benchmarks and test instructions](BENCHMARK.md).

Install the Windows x64 release ZIP using Blender 5.3 > Preferences > Add-ons > Install from Disk. Enable RCSA separately for the formation tools. Use Formation > Preview in Game to launch the bundled GroundView viewer with a temporary copy of the current animation.

For development, GROUNDVIEW_EXE can override the bundled viewer. To package a release, run python package.py path/to/GroundView.exe using a Windows x64 build with embedded PCK and the demo dataset. Keep local show.json out of distribution builds.

Close GroundView and stop playback before choosing Update from ZIP. Select a trusted bundled release. The Toolkit reloads automatically in the current Blender session.

## Development

Use Blender 5.3 on Windows x64 with RCSA installed separately. Clone this repository and build [GroundView](https://github.com/Kimyobu/GroundView) using its Windows Desktop preset. Run python checks.py, then python package.py with the path to your trusted GroundView.exe. Install the resulting ZIP through Blender's Install from Disk menu.

The source repository excludes the viewer binary and the external RCSA add-on. The ZIP updater checks names, sizes and Python syntax. Only choose packages from a trusted source because installation runs Python code. Test updates in a separate Blender profile with a sample scene before distribution.

Based on the supplied Formation Toolkit 3.3.0, with subsequent changes developed with Codex. Independent project, unaffiliated with RCSA.
