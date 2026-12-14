# Capture an interior someone else can reconstruct

## Start on the phone

Check for LiDAR on the device. Offer [Modelar](https://apps.apple.com/app/id1572844190) for an App Store route with free point cloud export. For open-source capture, [LiDAR Scanner](https://github.com/Dominik-Hagmann/lidar-scanner-ios) requires a Mac and Xcode. Choose Point Cloud mode and keep its separate images. In [Polycam](https://learn.poly.cam/hc/en-us/articles/27756102599572-What-File-Types-Can-Polycam-Export), check the available formats first. Space Mode on Free offers a glTF mesh. Direct point cloud export is listed under Business and Enterprise.

Already captured the room? Start with that file. Otherwise scan a corner and a doorway first. Check that the agent can read the export before you walk the whole room.

### What to export from Modelar

Read [the Modelar field guide](modelar.md) before advising on menus, photos, missing coverage or a second pass. Keep guidance to one step that matches the person's screen.

1. Choose **Point Cloud → PLY** with colour (RGB). Choose **Z up** and metres if offered. Save the settings or a screenshot. You can hand over the cloud while a textured mesh is still building. A PLY from the mesh menu can contain faces.
2. Already chose **Y up**? Keep it. Tell the agent the original setting. The reader converts `--up y` to `(x, -z, y)` internally. Never rotate it a second time. File names and numeric suffixes do not identify the axis.
3. Keep the original capture. A second axis, CSV or LAZ export of it repeats the same observations. Use one PLY for analysis. LAZ is useful for archiving. A scanner CSV with millions of coordinates is separate from `measurements.csv`, which records distances you checked by hand.
4. Save the photos too. If you have a [COLMAP export](https://apps.apple.com/app/id1572844190), preserve its images and camera data together. The agent must verify the coordinate transform before using the poses. The room scripts do not import a COLMAP project directly.

The agent should read the header and run `python3 scripts/cloud.py "PATH"`. Check for faces or Gaussian properties. If the file contains a mesh or splat, try exporting points from the same capture before considering a new visit. Plain whitespace XYZ also works. A readable vertex list alone cannot certify this is a measured cloud.

### Walk the room

Start at the entrance. Keep the light steady. Walk slowly with a strip of the previous view still in frame. Sweep from floor to ceiling and turn gradually at corners. Pause at the jambs. Approach each recess from two angles. Lower the phone to see under a sill, desk or shelf where accessible. Keep furniture in place throughout.

Return to the entrance. Check for gaps at floor and ceiling edges and around openings. Look for doubled edges where the scan meets its starting point. Glass, reflections and furniture can leave gaps even after a careful pass. Show the agent the existing scan before repeating it.

**Take photos while you are there.** Photograph each wall from corner to corner. Then move closer for a sharp image of each requested detail. For a socket, keep a door frame or corner visible in the wider view. A side view can reveal the underside of a sill. A new angle helps more than several copies of the same view. Keep faces, screens and personal papers out of frame.

## If you have five minutes before leaving

1. Check the scan and wall photos together. If a detail is hidden, take a low or angled view before you leave.
2. Sketch the room order. Label one unmistakable opening and the side on which a door swings. Mark a start dot and an end dot for each reading. Photograph the sketch square-on.
3. Pick long, unobstructed distances in both directions. Keep some in other rooms for checking later. Record at least one clear floor-to-ceiling height per distinct level. Across a doorway, take a continuous distance spanning two rooms if possible.
4. For a fitted element, measure where it will actually sit. Include both diagonals, opposite sides, the two reveals, head and sill. Record finished faces, height above the local floor, units and whether trim is included.
5. Label the room and wall for each photo. To locate a fitting, measure to its centre along the wall from a named corner and up from the finished floor. Record the units.

For example, write “R2, west plaster to east tile, 1,200 mm above the floor, along the line through the window centre, 3,625 mm. Check only.” If you cannot recover an endpoint, tell the agent it is unknown.

## What to give the agent

| Available evidence | Use |
| --- | --- |
| PLY cloud or plain XYZ, units, up direction | Starting geometry. Keep the native export as well. |
| Marked-up floor plan, PNG or JPEG | Connect measurements to actual walls and identify rooms. A rough sketch can guide identification even if it cannot be registered. |
| Hand or laser readings | Check lengths independently and identify local drift. |
| Raw depth, confidence maps and camera poses | Revisit surfaces and place features from pixel observations. Confirm which frame each file uses. |
| Video or photos | Read finishes, hinges and occluded details. Metric reconstruction requires separate validation. |

For a mesh-only export, keep its original transforms and confirm units before sampling surfaces. Sample by area if possible. Unevenly spaced mesh vertices can bias medians. Mark the result as mesh-derived. For LAS, E57, LAZ or another format, use a trusted local converter and compare the point count, axis convention, offsets and extents before and after. The included readers take vertex-first PLY or whitespace XYZ. A file named `.sat` is outside this reader. Check its actual format and request a point export if needed.

A drawing with perspective, stretching or a different layout may never fit one similarity transform. Ask for a flat scan, a corrected raster copy or individual room crops. Keep the original and the pixel transform. If the drawing is purely schematic, use it for labels and make a scan-only review with the limitations visible.

## Privacy

The generated HTML embeds a sample of the actual scan, the drawing and project notes. Photos and capture archives may contain locations or identifying details. Use a private local folder. Check what your chosen agent sends to its provider before sharing files with it. These helper scripts run locally. A cloud-hosted agent has its own data handling.
