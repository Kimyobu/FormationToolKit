# Formation Toolkit · Source v4.2.14

[ภาษาไทย](README.md) · **English**　|　Blender 5.3 · Windows x64

| Quick downloads | What you need |
|---|---|
| [**Formation Toolkit 4.2.13 + GroundView ↓**](https://github.com/Kimyobu/FormationToolKit/releases/download/v4.2.13/FormationToolkit_4.2.13_Windows_x64.zip) | Install second. Use the same ZIP for offline updates. |
| [**RCSA EDU · RCSA UI Design ↓**](https://github.com/Kimyobu/FormationToolKit/releases/download/v4.1.0/RCSA_UI_Design_V1.zip) | Install first to create drones in Blender. |
| [**GroundView ↗**](https://github.com/Kimyobu/GroundView) | Explore the spectator simulator. The Toolkit ZIP already includes the app. |

[Installation](#install) · [MOTIONS error](#motions) · [First show](#first-show) · [Modules](#modules) · [Troubleshooting](#help) · [Latest release](https://github.com/Kimyobu/FormationToolKit/releases/latest)

## 1. What does Formation Toolkit do?

Formation Toolkit is a Blender add-on for designing drone shows with RCSA EDU. Create drones in **RCSA Tool**, then use **Formation** to arrange them into letters and shapes, animate movement, design lighting and check transitions.

For example, turn the front row into a circle while keeping its center in place. Check the transition with **Fix Timeline**, then choose **Preview in Game** to walk around the viewing area in GroundView.

This project is independent of [RCSA](https://www.rcsadrone.com/index_th.php). Install and enable the two add-ons separately.

<a id="install"></a>
## 2. Install or update

| Your setup | Method |
|---|---|
| New computer or fresh Blender 5.3 installation | [First installation](#fresh) |
| Working Toolkit 4.2.9 or newer | [GitHub updates](#online) |
| Toolkit 4.2.8 or an offline machine | [Update from ZIP](#zip) |
| Toolkit cannot start or MOTIONS is missing | [Remove, restart and reinstall](#motions) |

<a id="fresh"></a>
### 2.1 First installation

1. Install [Blender 5.3 for Windows x64](https://download.blender.org/release/Blender5.3/) and launch it.
2. Download both ZIPs from the table above. Keep them intact. You can copy both files to other machines for offline installation.
3. Open **Edit → Preferences → Add-ons**. Click the upper-right dropdown, choose **Install from Disk…** and select `RCSA_UI_Design_V1.zip`. Find **RCSA UI Design** and enable it.
4. Repeat with `FormationToolkit_4.2.13_Windows_x64.zip` and enable **RCSA Formation Toolkit**.
5. Close Preferences. Hover over the **3D Viewport** and press **N** if the sidebar is closed. Look for both **RCSA Tool** and **Formation**.

> Choose the Windows x64 release asset. **Source code (zip)** and **Code → Download ZIP** omit the packaged GroundView app. The updater reads `FormationToolkit-update.json` automatically.

<a id="online"></a>
### 2.2 Manual and automatic GitHub updates

Save your scene, stop playback and close GroundView. Enable **Allow Online Access** in Blender Preferences and open **Formation → 12 Setting**.

- **Update now** — Click **Check for Updates**, review **What's New** and choose **Download & Install** when a newer version appears.
- **Automatic checks** — Enable this and set **Check interval** to 15 minutes, 1 hour (default), 6 hours or 24 hours while Blender is running.
- **Auto Install** — Turn this on to install a new version after an automatic check in an idle session. It defaults to off. Save your changes and return to Object Mode.
- **Update Channel** — Choose **Stable** for the team or **Beta** to include pre-releases.

GroundView updates with the Toolkit. Manage RCSA EDU separately.

<a id="zip"></a>
### 2.3 Update from ZIP or offline

1. Download the Windows x64 ZIP from [Releases](https://github.com/Kimyobu/FormationToolKit/releases/latest) on a connected computer and copy it to the target machine.
2. Save your scene, stop playback and close GroundView. Choose **Formation → 12 Setting → Update from ZIP**. On older versions look for **Update from ZIP** in the Formation panel.
3. Select the Toolkit ZIP, confirm and check the version in the panel. If the button is missing, use section 2.4.

<a id="motions"></a>
### 2.4 Upgrade from a version without MOTIONS or recover a failed install

The 4.2.14 source refreshes Toolkit submodules when Blender reloads the package after an in-place installation. If it still fails to start, follow the steps below.

If installing over an older release produces this error, remove the Toolkit and **close all Blender windows before reinstalling**. This sequence resolved the reported issue.

```text
AttributeError: module 'formation_fix_rcsa.selection' has no attribute 'MOTIONS'
```

1. Back up your `.blend` file and open **Edit → Preferences → Add-ons**.
2. Expand **RCSA Formation Toolkit** and choose **Remove** or **Uninstall**. Leave **RCSA UI Design** installed.
3. **Close every Blender window, then reopen Blender.** Restarting clears older Python modules that can stay loaded when you toggle the add-on.
4. Choose **Install from Disk…**, install the Toolkit ZIP above and enable it. Check that **Formation → 09 Model & Animation** opens.

<a id="first-show"></a>
## 3. Make your first two-keyframe show

1. In a practice scene, create drones with **RCSA Tool** and select a group.
2. At frame 1 open **Formation → 04 Shapes**. Enable **Selected Drones** and **Keep Original Center**, choose a circle and click **Key Selected Drones**.
3. At frame 121 select the same drones, choose another shape and click **Key Selected Drones** again.
4. At frame 60 open **07 Fix Timeline → Preview**. Review spacing and speed before applying changes.
5. Click **Preview in Game** to see the show in GroundView. Press **P** to pause or resume. Click **?** for controls.

These frames are practice values. If a setting fails, try **Find Suggestion** where available. **Apply Suggestion** fills the inputs so you can review them before applying the formation.

<a id="modules"></a>
## 4. Choose a module

| Module | Use it to |
|---|---|
| 01 Grid & Text · 02 Lines / XYZ | Arrange grids, lettering and lines along axes. |
| 03 Image · 04 Shapes · 05 Model | Build formations from images, shapes and 3D models. |
| 06 Check · 07 Fix Timeline | Check a formation and preview transition corrections. |
| 08 Drone Brush | Set **Plane → View** to draw from any view. Press Backtick during drawing to open the View Pie. |
| 09 Model & Animation | Animate waves, wing flaps and movement along a chosen axis. |
| 10 LED & Groups · 11 Light Effects | Group drones, assign colors and animate lights. Shared palette edits also affect RCSA. |
| 12 Setting | Set **UI Lang** and **Doc Lang** independently and manage updates. |

<a id="help"></a>
## 5. Troubleshooting and final checks

| Symptom | What to check |
|---|---|
| Missing Formation tab | Enable both add-ons and press **N** over the 3D Viewport. |
| Cannot reshape selected drones | Check that RCSA EDU created the drones and they belong to the target group. |
| Missing MOTIONS | Follow [section 2.4](#motions), including the Blender restart. |
| GitHub unavailable | Check **Allow Online Access** and **12 Setting → Network Diagnostics** in 4.2.13. Use the [offline ZIP](#zip) if needed. |
| Need an older version | Use **Roll Back** if an update snapshot exists. Otherwise follow section 2.4 with a [previous release](https://github.com/Kimyobu/FormationToolKit/releases). |

**Before submission**, check neighboring transitions and replay the full show. Applying a formation checks spacing at the target frame. Fix Timeline checks the active segment. Confirm competition requirements with the organizer. Simulation results do not certify real flight safety.

[Advanced guide](ADVANCED.md) · [Performance benchmarks](BENCHMARK.md) · [Update benchmarks](UPDATE_BENCHMARK.md) · [Security](SECURITY.md)
