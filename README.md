# Formation Toolkit 3.7

Install the Windows x64 release ZIP using Blender 5.3 > Preferences > Add-ons > Install from Disk. Enable RCSA separately for the formation tools. Use Formation > Preview in Game to launch the bundled GroundView viewer with a temporary copy of the current animation.

For development, GROUNDVIEW_EXE can override the bundled viewer. To package a release, run python package.py path/to/GroundView.exe using a Windows x64 build with embedded PCK and the demo dataset. Keep local show.json out of distribution builds.

Close GroundView and stop playback before choosing Update from ZIP. Select a trusted bundled release. The Toolkit reloads automatically in the current Blender session.

## Development

Use Blender 5.3 on Windows x64 with RCSA installed separately. Clone this repository and build [GroundView](https://github.com/Kimyobu/GroundView) using its Windows Desktop preset. Run python checks.py, then python package.py with the path to your trusted GroundView.exe. Install the resulting ZIP through Blender's Install from Disk menu.

The source repository excludes the viewer binary and the external RCSA add-on. The ZIP updater checks names, sizes and Python syntax. Only choose packages from a trusted source because installation runs Python code. Test updates in a separate Blender profile with a sample scene before distribution.

Based on the supplied Formation Toolkit 3.3.0, with subsequent changes developed with Codex. Independent project, unaffiliated with RCSA.
