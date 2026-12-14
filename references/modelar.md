# Modelar field guide for the agent

Read this when the person uses Modelar or you are considering another pass. You handle files, settings checks and alignment. Give the person **only the next physical action**. Use their language and a feature they can see.

## Answers you can rely on

The [developer’s app overview](https://modelar.ai/) describes reviewing the photos from a scan and measuring the model. The [developer’s App Store listing](https://apps.apple.com/app/id1572844190) lists the supported Apple LiDAR devices, live coverage, images, local coordinates and exports. It lists PLY in **both** the point cloud and mesh groups. The app can export a COLMAP project with pictures and camera data. Keep those files together if supplied. Verify registration before using them to place anything.

These public sources were checked on 14 December 2026. They describe features. They do not establish that the person's installed version can reopen a finished session for more scanning. Never invent a Resume, Merge or Add Scan button. Check these sources again when connected and a label or capability matters. Offline, use this guide. If the screen differs, ask for a cropped screenshot of that one menu, with personal content hidden. Match visible labels and give just the next tap. The directions below are our field practice.

## First time in the room

1. Confirm they have the right app and a LiDAR-equipped device if it is unclear. Offer the official app link. Ask for the doorway and a corner as a short trial. If a scan already exists, skip the trial.
2. While they walk, ask for slow overlapping sweeps. Include the edges where walls meet the floor and ceiling. Go low enough to see the underside of a sill. For adjoining rooms, keep a door frame in view as they cross it. Include the same doorway on the way back. Ask them to keep a wide wall photo and close-ups of anything they want to find later.
3. For export, ask for **Point Cloud → PLY** with colour. If offered, choose metres and Z up. Y up is fine when already exported. One PLY and, if needed, a screenshot of export settings suffice. The agent checks the header, units and direction. Do not make the user rotate a file or export every format.

## Before asking anyone to move again

| What you need | Least work for the person |
| --- | --- |
| The socket, hinge, sill or a wall identity | Inspect the supplied photos. If missing, ask them to look through that capture's pictures for a wider view. A single ordinary photo may suffice. |
| A reliable size, including a furniture clearance | Mark the endpoints using words they recognise. Request one actual tape or laser reading there. A measurement inside the scanning app uses the same scan. |
| Geometry under a sill, around a corner or through a doorway | Compare both plan slices, wall images and the original points. Check for furniture, glass, reflection or a closed door first. Ask for a short new pass only if the missing shape changes the result. |
| A PLY with faces, an uncertain axis, or a duplicate export | Correct the export or read the settings. A new scan is unnecessary for that issue. |

## If a short pass is justified

Name the exact gap, what it prevents, and an easy start and end. For example, “The desk hides the left end of the sill. Start at the door frame, keep the corner in view and lower the phone as you pass the sill. Finish back at the door.”

- **Capture still active.** Use the live coverage view. Revisit that strip in the same capture if tracking is stable. Approach from a different angle. Stop when the missing edges are visible. If tracking jumps, retain both versions separately.
- **Capture already saved.** Keep the original. Record a separate short scan with the same stable corner, doorway and some floor or ceiling in view. Export it separately with the earlier settings. If they have left, keep the uncertain part labelled and continue.
- **Back at the computer.** Work in a second private case. Check units, up direction and whether this is truly a second capture. Pick corresponding fixed landmarks spread in space, including at least three non-collinear matches. Estimate a rigid transform with positive orientation. Check another landmark outside the fit and compare the same surfaces in the overlap. Keep the transform, evidence and residuals. If the fit is ambiguous or inconsistent with a required tolerance, keep the scans separate. A local close-up can still identify a feature.
- Update the original working case only from supported observations. Run the same review again. Say what changed in that location. A second export of the first scan does not improve coverage. The tool does not automatically merge captures.

After a failed attempt, change the angle, use existing photos or accept a labelled gap. Avoid repeatedly sending the person around the entire home.
