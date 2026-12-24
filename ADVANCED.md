# Formation Toolkit 4.2.13

Back up the scene before updating. Use the Windows x64 add-on ZIP with Update from ZIP or Blender's Install from Disk. Enable RCSA EDU first.

## 12 Setting

Stable uses GitHub Latest with ETag revalidation. Beta compares the most recent 100 public releases. If Python has no result after two seconds, the worker also starts Windows system curl for API metadata and accepts the first validated result. A transient connection failure starts curl immediately. Slow checks can use two API requests. ZIP transfers stay sequential. Stable also supports a JSON backup. When GitHub supplies an asset ID, ZIP retries alternate between the release URL and the asset API. Publish one Windows x64 ZIP named FormationToolkit_4.2.13_Windows_x64.zip for v4.2.13, substituting the matching version for subsequent builds. For beta releases use tags such as v4.3.0-beta.1 and the matching 4.3.0 version tuple. A release needs a GitHub SHA-256 digest. For Stable, attach the generated FormationToolkit-update.json alongside its exact ZIP before publishing as Latest. It supplies the size, URL and SHA-256 during transient API failures. The worker validates the selected metadata locally and downloads directly. A partial download can resume within the same job. Saved release details expire after 24 hours.

The startup check respects Blender online access and skips background rendering sessions. Automatic installation only runs on an automatic check in a clean Object Mode session. Close GroundView before updating. Roll Back disables auto-install. One previous ZIP is kept under the Blender config directory in formation_toolkit.

## 09 Model & Animation

Select drones on a hold, choose the motion and frame range, then use Preview Motion before Bake Motion. Find Suggestion keeps the motion and movement axis. Apply Suggestion changes settings only.

## 11 Light Effects

Extra FX offers seven patterns. Aurora, Rainbow and Comet support Move Axis. Use a shared RCSA palette or copy it to Set Color before editing independently. Bake writes LED keys at both endpoints.

## 10 LED & Groups

* Set Start and End, then Analyze Formation. This checks the straight motion between endpoint poses for the full RCSA collection, including unlit drones. It ignores intermediate keys. Free rematch is a lower bound, not a solved assignment.
* Split by drone number (A count, remaining B) or assign selected drones to A, B or C. Group tags persist on objects. Use Select and Selected Drones in the formation tools to design each group separately.
* Pre-position groups. Generate Crossfade writes linear RCSA object color keys from source base color to black and target black to base color. It replaces endpoint colors and refuses interior LED keys. Check the adjacent animation too. No position keys are changed. LED effects baked later may replace these keys.


For an upgrade from 3.7.0, use Install from Disk with the 4.2.13 ZIP and restart Blender, or run Update from ZIP twice, first with the 3.7.1 bridge and then with 4.2.13. Build the bridge with python bridge.py followed by the path to the trusted 3.7.0 release ZIP. The legacy updater rejects the new worker modules. Save a backup before updating.

## Smart 3D Fix Timeline

Place the playhead between two matching location keys. Choose Preview. Enable Repair Precision to correct rounding deficits up to 0.00001 m (maximum displacement 5 mm). Check the reported change before applying. A repaired endpoint may affect adjoining segments, which must be rechecked.

Auto 3D uses Y depth by default for XZ artwork. Choose Z for XY. Keep Plane suppresses deviations on that axis. Original uses the previous fixed-endpoint solver without depth limits. Optimize Assignment can change destinations among identical end-frame object colors on the final location segment for 2–2500 drones. Disable it to retain individual destinations. Object color does not account for custom shader effects.

Keep Original Frames prevents extensions. Otherwise Smart Timing proposes the shortest validated duration found in a bounded search. Use Apply Suggested Timing to commit a longer preview, or Fix Timeline for unchanged timing. Disabling Smart Timing permits immediate extension. You can scrub within the same pose interval before confirming. Changed inputs trigger a fresh preview on confirmation. Check the reported cause and confirm again. Applying a new formation, undo, redo and loading a file clear the cached result. Back up the scene first.

## Formation tools

Selected Drones > Keep Original Center (default on) places the new formation at the mean world XYZ of the selected drones on the current frame. This translates even a World coordinates model. Disable it for absolute placement. If the centered shape exceeds the flight area, Apply stops without moving the group.

Apply uses shared meshes and cooperative batches. Fix Timeline runs its solver with the bundled Windows Python. Use Cancel or Esc to stop a job. Keep the scene unchanged while a job is active. Apply reports endpoint spacing warnings and does not validate paths. Fix Timeline checks the active segment only. Moving neighbors are sampled every quarter frame. This simulation does not certify a real flight. See [benchmarks and test instructions](BENCHMARK.md).

Install the Windows x64 release ZIP using Blender 5.3 > Preferences > Add-ons > Install from Disk. Enable RCSA separately for the formation tools. Use Formation > Preview in Game to launch the bundled GroundView viewer with a temporary copy of the current animation.

For development, GROUNDVIEW_EXE can override the bundled viewer. To package a release, run python package.py path/to/GroundView.exe using a Windows x64 build with embedded PCK and the demo dataset. Keep local show.json out of distribution builds.

Close GroundView and stop playback before choosing Update from ZIP. Select a trusted bundled release. The Toolkit reloads automatically in the current Blender session.

## Development

Use Blender 5.3 on Windows x64 with RCSA installed separately. Clone this repository and build [GroundView](https://github.com/Kimyobu/GroundView) using its Windows Desktop preset. Run python checks.py, then python package.py with the path to your trusted GroundView.exe. Install the resulting ZIP through Blender's Install from Disk menu.

The source repository excludes the viewer binary and the external RCSA add-on. The ZIP updater checks names, sizes and Python syntax. Only choose packages from a trusted source because installation runs Python code. Test updates in a separate Blender profile with a sample scene before distribution.

Based on the supplied Formation Toolkit 3.3.0, with subsequent changes developed with Codex. Independent project, unaffiliated with RCSA.
