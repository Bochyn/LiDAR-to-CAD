# Capture an interior someone else can reconstruct

## Start on the phone

Check for LiDAR on the device. Offer [Modelar](https://apps.apple.com/app/id1572844190) for an App Store route with free point cloud export. For open-source capture, [LiDAR Scanner](https://github.com/Dominik-Hagmann/lidar-scanner-ios) requires a Mac and Xcode. Choose Point Cloud mode and keep its separate images. In [Polycam](https://learn.poly.cam/hc/en-us/articles/27756102599572-What-File-Types-Can-Polycam-Export), check the available formats first. Space Mode on Free offers a glTF mesh. Direct point cloud export is listed under Business and Enterprise.

Try exporting a small patch as a PLY point cloud, ideally with RGB, or plain XYZ. Keep the original file. Establish units and which axis is up. Read the header and run `python3 scripts/cloud.py PATH`. Inspect the file for mesh faces or Gaussian properties first. If it is a mesh or splat, request the actual point cloud or follow the conversion guidance below. A readable vertex list alone cannot certify this is a measured cloud.

## If you have five minutes before leaving

1. Walk the perimeter slowly. Give the scanner overlapping views as you pass a doorway. Revisit the starting opening and compare the two ends of the loop. Capture both faces of partitions where accessible.
2. Sketch the room order. Label one unmistakable opening and the side on which a door swings. Mark a start dot and an end dot for each reading. Photograph the sketch square-on.
3. Pick long, unobstructed distances in both directions. Keep some in other rooms for checking later. Record at least one clear floor-to-ceiling height per distinct level. Across a doorway, take a continuous distance spanning two rooms if possible.
4. For a fitted element, measure where it will actually sit. Include both diagonals, opposite sides, the two reveals, head and sill. Record finished faces, height above the local floor, units and whether trim is included.
5. Photograph each important fixture once in context and once close up. For a sill, photograph its exposed side. For a switch, include the nearest door jamb. Label the room and wall in your notes.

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
