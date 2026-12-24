# Formation Toolkit

**Formation Toolkit 4.2.13** · [Windows x64 ZIP](https://github.com/Kimyobu/FormationToolKit/releases/download/v4.2.13/FormationToolkit_4.2.13_Windows_x64.zip) · [Animation guide](ADVANCED.md)

[ภาษาไทย](README.md) · **English**

Use **Formation → 12 Setting → Language** for independent English or Thai labels and hover help. In new scenes the brush starts in Live mode. Shared palette edits also affect RCSA. Preview in Game opens GroundView Midnight.

Formation Toolkit is a Blender add-on for designing drone shows with RCSA EDU. You can reshape part of a fleet, for example by turning a row of drones into a circle while leaving the rest in place. Use **Fix Timeline** to check the transition and **GroundView** to see the show from the audience’s perspective.

## 08 Drone Brush

Set Plane to View to draw from any direction in orthographic or perspective view. Center sets a world point on the plane. Press Backtick in the viewport during Start Drawing to open Blender's View Pie. Each stroke keeps its starting plane. Finish polylines and Bezier paths with Enter before changing views.

## Preview in Game

Frame export now supports cancellation and launches GroundView in the background. Press G for a separate editing camera, Tab to toggle free look, and Enter or Esc to return to the spectator view.

From 4.2.9, choose **12 Setting → Check for Updates → Download & Install**.

## Updating from 4.2.8

Close GroundView, save your scene and use Update from ZIP once to install 4.2.13. Future releases are available under **12 Setting**. Enable Allow Online Access in Blender to check GitHub, or continue using offline ZIPs. Checks run hourly by default. Choose 15 minutes, 1, 6 or 24 hours under Check interval. Interrupted downloads retry within the same job and verify SHA-256 before installation. Stable excludes pre-releases, Beta includes them. Read What's New before selecting Download & Install. Automatic installation is opt-in. GroundView ships with every Toolkit ZIP.

Roll Back becomes available once this updater has backed up a previous installation. Updating from 4.2.8 with the old updater does not create that snapshot.

## About RCSA and RCSA EDU

[RCSA](https://www.rcsadrone.com/index_th.php) is a Thai association that promotes model aircraft and radio control sports. **RCSA EDU** is an educational Blender add-on for creating simulated drones, setting colors, animating movement and running basic checks.

Formation Toolkit works with drones created by RCSA EDU. Install and enable both add-ons separately. Formation Toolkit is an independent project with no official affiliation with RCSA.

## Installation on Windows x64

Use **Blender 5.3**. Install RCSA EDU first, then Formation Toolkit 4.2.13 using the links below. Keep both ZIP files intact.

### 1. Install Blender

1. Get the Blender 5.3 installer for Windows x64 from [Blender Downloads](https://www.blender.org/download/). If the page lists a different version, check the [Blender release archive](https://download.blender.org/release/).
2. Run the installer, follow the prompts, launch Blender and choose **File → New → General**.

### 2. Install RCSA EDU

1. Download [RCSA_UI_Design_V1.zip](https://github.com/Kimyobu/FormationToolKit/releases/download/v4.1.0/RCSA_UI_Design_V1.zip).
2. Open **Edit → Preferences → Add-ons**, click the upper-right dropdown and choose **Install from Disk…**.
3. Select the ZIP and confirm. Search for **RCSA UI Design** in Add-ons and make sure its checkbox is enabled.
4. Close Preferences. Hover over the **3D Viewport** and press **N** if the sidebar is closed. Look for **RCSA Tool**, **Model & Animation** and **Safety Check**.

### 3. Install Formation Toolkit

1. Download [FormationToolkit_4.2.13_Windows_x64.zip](https://github.com/Kimyobu/FormationToolKit/releases/download/v4.2.13/FormationToolkit_4.2.13_Windows_x64.zip). GroundView is included.
2. Return to **Edit → Preferences → Add-ons → upper-right dropdown → Install from Disk…**, select the Toolkit ZIP and confirm.
3. Search for **RCSA Formation Toolkit** and make sure it is enabled. Close Preferences and open the **3D Viewport** sidebar. You should now see both **Formation** and **RCSA Tool**.

## Try your first formation

1. In a practice scene, create drones with **RCSA Tool** and select the group you want to reshape.
2. Go to the desired frame, open **Formation**, choose **Selected Drones** and pick a shape. Leave **Keep Original Center** enabled to center the shape on the group’s current average position.
3. Click **Apply** to key the positions at this frame. Review spacing warnings, then move to another frame and create a second shape with the same drones.
4. Place the playhead between the two keyframes. Use **Preview** in **Fix Timeline** to review the transition before applying changes. Choose **Formation → Preview in Game** to watch the show in GroundView.

> Back up your scene before editing the timeline or updating add-ons. **Apply** checks spacing at the formation frame. **Fix Timeline** checks only the active segment. Recheck adjacent segments and the full show. Simulation results do not certify real flight safety.

If tabs are missing, hover over the **3D Viewport** when pressing **N** and check that both add-ons are enabled. If the tabs appear but you cannot apply a shape, check that you selected drones created with RCSA EDU.

## Further reading

- [Advanced tools and upgrades](ADVANCED.md) covers Smart Timing and modules 09–12.
- [Benchmarks and testing](BENCHMARK.md) · [GroundView source](https://github.com/Kimyobu/GroundView)
