# Formation Toolkit 3.7

Install the Windows x64 release ZIP using Blender 5.3 > Preferences > Add-ons > Install from Disk. Enable RCSA separately for the formation tools. Use Formation > Preview in Game to launch the bundled GroundView viewer with a temporary copy of the current animation.

For development, GROUNDVIEW_EXE can override the bundled viewer. To package a release, run python package.py path/to/GroundView.exe using a Windows x64 build with embedded PCK and the demo dataset. Keep local show.json out of distribution builds.

Close GroundView and stop playback before choosing Update from ZIP. Select a trusted bundled release. The Toolkit reloads automatically in the current Blender session.
