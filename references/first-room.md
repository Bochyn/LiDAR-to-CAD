# From the first file to the walkthrough

Use the person's language. Keep one working directory per scan outside this repository. Leave the originals untouched.

For Modelar, use [the field guide and source links](modelar.md). An existing capture can contain exactly the photo you need. Check before asking someone to go back.

## Before they start moving

If the person has no scan yet, give the next action and a preview of the walk and photos in the **first reply**. Adapt this example to their app and requested details.

> First scan the doorway and one corner. In Modelar export Point Cloud → PLY in colour, with Z up and metres if available. Send me that file and the export settings so I can check them.
>
> When we walk the room, move slowly, overlap each view and lower the phone to see under the sill and desk. Before leaving, take one wide photo of each wall and a close-up of each outlet. Keep a corner or the doorway in the wide shot so I can tell similar outlets apart.

After the sample passes, use [the capture checklist](capture.md#walk-the-room). Prompt for independent measurements while the person can still take them. If a full scan is already available, go straight to inspection. Never request a sample just to repeat a completed step.

## On receipt

1. Inspect the file contents and raw bounds (`python3 scripts/cloud.py PATH`). Confirm source units and up direction. A file extension does not establish either. A mesh needs a genuine point cloud export or a separately documented surface sampling step. If the person only has a mesh, explain how to obtain a cloud and what accuracy is lost.
2. Ask which room, details and use matter. One question at a time. If still on site, prioritize anything that would require another visit. Use [the capture guide](capture.md). Offer a marked sketch and measurements. Proceed with available data.
3. For one room run `python3 scripts/room_tool.py start PATH CASE --units m --up z --want Door --want Outlet` with the confirmed units, axis and labels. Quote paths and multiword categories. Use a fresh CASE. The command creates a copy of the cloud, `survey.json`, `photos/`, `details.json`, `report.json` and `review.html`. No packages are required. For an existing case use `update` below.

## Update one review

Use `--lang pl` for the Polish controls or `--lang en` for English. The choice persists on updates. Write the task, notes and inventory in the person's language. For other languages use the English controls and translate the current step in chat.

Read the tool's `inspection.path` privately with your local vision tool if allowed. The PNG has two columns. The first row shows horizontal slices at two heights, with positive Y at the top. For a fitted rectangular room, the next rows show the north and east walls, then the south and west walls, viewed from inside. Those are local directions. Each view samples points within 400 mm of its wall and can include furniture. Map a window or doorway to its wall using independent evidence. If vision is unavailable, inspect the numeric sections and ask for one recognisable landmark. Never claim to have seen a file you cannot open.

Set `--focus-wall east` only if the **next** step concerns that wall. The **Show this wall** button faces it. The `--wall` option describes the **attached photo** and may differ. Use `--focus-wall none` for a general step. Use `--ask` for one action and `--change` for a short explanation. Read the resulting JSON, check that the question makes sense, and correct it before sharing.

Run these commands from the skill folder. Replace the example paths, directions and words with actual evidence. Keep one private case for this scan. Each command returns one JSON object. On a nonzero exit, read the error on stderr, fix the cause and retry. Never present an older file as current.

1. `python3 scripts/room_tool.py status "CASE"` reads the last review. Check `view`, `iteration.ask`, `warnings`, `wall_checks` and `checks`. The ID tracks survey inputs. Photo changes affect the inventory ID. The review number tracks both, plus the agent's notes. Start a new case only for a new scan.
2. Open the 3D view before asking for more. Drag to rotate and move the slider. Choose **Point cloud** and tap a point for its local XYZ. Use the wall view to investigate gaps. Wall names are local axes. Translate them into recognizable features such as “the wall with the window”. Explain what you can see and request one missing observation in chat. Ask for a photo, a measurement or a short description. Never make the person search for model errors.
3. Inspect the response. Apply supported changes to `survey.json`, `measurements.csv` or `details.json` yourself. Run `update` once with a short description and the next request. Give the person the same link. Keep revision numbers in your notes. The page updates when reopened or refreshed. It has no upload service or file watcher.

```sh
python3 scripts/room_tool.py update "CASE" --focus-wall north \
  --ask "Send a photo of the wall with the window in chat." \
  --change "The monitor hides part of the sill. Stand slightly to one side to show both ends."
python3 scripts/room_tool.py update "CASE" --wall north --photo "window-wall.jpg" --focus-wall north \
  --ask "Measure from the floor to the top of the sill on the left." \
  --change "I can see both ends now. That height will let me place the sill above the radiator."
```

A wall photo is context. It neither creates a fixture nor changes any dimension. Use a confirmed local wall only. A detail photo requires an existing ID in [the inventory](viewer.md). Record the real item as unverified with no coordinates until you can locate it. Use a clean, correctly oriented JPEG or PNG copy under 5 MB without EXIF or XMP. Convert HEIC locally if needed. If Pillow and pillow-heif are available use `python3 scripts/photo.py "INPUT.HEIC" "NEW.jpg"` and inspect the resulting copy for sensitive details. Keep originals outside the case. Verify a new opening against a second cut and the photograph. Leave unsupported geometry unresolved.

The review embeds a reproducible sample of up to 360,000 points. **Overlay** cuts the ceiling and near sides away for visibility. **Show this wall** limits the cloud to a shallow band at the selected face. Drag or use **Fit room** to return. Review the original scan for evidence that may be clipped or sampled out. **Plan and measurements** holds the section and map. The decision stays hidden during this work. The tool can request a decision but cannot grant it.

## Answer before asking for approval

Open `report.json` and `review.html`. Follow [scan quality](quality.md) to check geometry, independent distances and item evidence separately. A stated scan-to-tape limit goes in `--tolerance-mm` when preparing a new case or `check_tolerance_mm` when revising it. A [wall fit](quality.md#wall-fit) limit goes in `--wall-tolerance-mm` or `wall_tolerance_mm`. Without a stated limit, report the differences and leave the limit unset.

Give the user the current result in their language. Name a recognizable wall, the weakest evidence and the next step. For example, “I can trace the room. The area beside the entrance has little coverage. I’ll compare it with your doorway photo before asking for another pass.” Finish checks on existing material before sending someone back to the room.

## Examine the proposal

The starter looks for horizontal and vertical planes in a bounded sample. It uses a horizontal rotation, two opposing bands on each axis and a median of distances in matched patches. It assumes an upright room. It cannot infer construction thickness, automatically separate adjoining rooms, level a tilted floor, distinguish a wardrobe from a wall or recognize arbitrary fixtures. Its 100 mm shell thicknesses are placeholders. The Y axis in the working frame points to the wall called north, unrelated to geographic north.

- Compare sections at several heights. Check the floor and ceiling, wall faces, recesses, a mirror, large furniture and points outside the outline. Check the worst variation first. A small spread within matched patches cannot detect every systematic error. Report proposed model spans as high face minus low face. The median of paired differences can differ from this.
- If the proposal is visibly wrong, **discard or correct it before asking for approval**. For a section-only result, inspect a different slice, check conversion and measure the missing faces. Use [the manual recipe](modeling.md) for a suitable rectangle. For a recess or stepped outline, [trace the walls](modeling.md#trace-a-stepped-outline) and check the new overlay. For several rooms or angled walls, keep a complete reference cloud, isolate a room on a copy or create custom geometry. Obtain a separate layout review if the supplied preview cannot show it. Never fill gaps silently.
- Add a supplied plan and marked dimensions using [the input guide](case.md). Compare independent readings as described in [measurement](measurement.md). Report the largest discrepancy and name the affected surface. Without independent measurements explicitly label scale unverified.
- Locate door and window edges from the section, wall elevations and photos. Add justified cuts under `room.openings` in `survey.json` using the [example](../examples/room/survey.json). Confirm which face and which end the offset starts at. A closed door can produce points inside a gap. Review every warning.

## Locate each requested detail

Make a local contact sheet from the photos or video. Group by wall. For every distinct object compare the wider view and a second view if available. A mirror, two photographs or two sockets in one faceplate are common causes of duplicate counts. Prefer a measured offset and height. For registered photos, use the projection method in [modeling](modeling.md) and check a second view before treating the location as inferred. For unregistered photos ask the person for a targeted missing measurement. For example, “I can see the plate beside the bed. Can you measure the centre from the door corner and from the floor?”

Write [details.json](viewer.md) yourself. Record evidence, measured versus inferred dimensions and uncertainties. A photo alone can support identity without enough evidence for a position. Keep a missing category in `requested` without a fabricated coordinate. Keep an unplaced record with `status: unverified` and no coordinates. Put known remaining counts in `unresolved`, including unverified instances. Filters count inventory records. Report how many have a location and how many still need evidence. Offer **Point cloud** picking to clarify a disputed location. Show the person an inventory and evidence gaps before delivery.

## Room sizes

For a single rectangular room, use the interior faces in the reviewed X, Y and Z sections. The page calculates floor area and volume in metres before rounding for display. Check each face, the actual footprint and the ceiling height. Treat these numbers as estimates. They do not account for sloping ceilings or deductions for fixtures.

For a traced layout, each `spaces` rectangle is just a camera view until you add `"clear_z_mm": [floor, ceiling]` to that space. Only add it when `rect_mm` follows the four **inside** faces. For example, a room with a level floor at 0 and a ceiling at 2600 mm uses `"clear_z_mm": [0, 2600]`. Verify both elevations in the same frame. Check for missing recesses and shared walls. Overlapping interiors and intersections with a wall or slab are rejected. The total covers only the named rooms and appears only if every one has clear faces. Leave irregular areas unmeasured until there is a supported calculation. Never use a camera crop or the whole scan's bounding box as floor area.

## Several rooms

- With a **single connected scan**, run `python3 scripts/room_tool.py start "PATH" "CASE" --home --units m --up z` using the confirmed settings. This preserves the common coordinate frame. Show the real cloud immediately. Name rooms from the person's description or plan. Ask about the entrance only if it is unclear.
- Use [local coordinates](case.md) for all walls, spaces and details. After `start --home`, apply the configured up axis and units, subtract `origin_mm`, then rotate by `yaw_deg` before using coordinates from the original cloud. Compare two distant corners with the overlay before trusting any areas.
- Use the plan cuts in `inspection.path` and the full cloud to identify adjoining rooms. In `survey.json` add `"spaces": [{"name": "Living room", "rect_mm": [0,0,3900,3800]}, {"name": "Study", "rect_mm": [4000,0,6900,3800]}]` with the actual names and local [min X, min Y, max X, max Y] in mm. Each rectangle is a camera target. Verify that switching rooms takes the person to the right place. This list never creates walls or asserts adjacency.
- Trace a [shared layout](modeling.md#trace-a-stepped-outline) using the measured faces. Count each shared wall once and cut the passage between rooms. Check the same jambs from both rooms and check a distance spanning them if possible. Use `at_mm` and explicit parts for supported details. See [the fictional home generator](../examples/home/generate.py). Update the same working review. Have the person check one recognisable route before approving. A cloud-only confirmation cannot approve later geometry.
- **Separate scans** have different origins. Keep individual reviews until common features and independent checks establish a fit. Use the registration checks in [the field guide](modelar.md). If registration is ambiguous, keep separate room views. Never place two rooms side by side based only on their names.

## Trying furniture

Keep the survey and the person's original download unchanged. Ask which piece and where only when needed. For an IKEA item, use the exact variant, verified product dimensions and a supplied or permitted model. A simple envelope of those dimensions is fine for a first look. Label it as proposed furniture. Keep it separate from measured objects and inventories. Make a separate design copy with its own name. Test door and drawer swings, the walking path and the actual space beside radiators, outlets and skirting. If clearance is tight, ask for a tape reading at that location before advising a purchase. A preview is not a guarantee of fit.

## Decision and delivery

1. Use a normal `update` after edits. Read the quality report and open the page. Only when the person wants the final result and has seen this version, run `python3 scripts/room_tool.py update "CASE" --request-confirmation`. Have them refresh the page, use **Confirm the layout → Save confirmation** and send the downloaded file back. Until then all requests and corrections belong in chat. Wait for their `approval.json`. Never author it yourself. If more evidence arrives, update the review and check it again before asking for a decision.
2. With a reviewed `room` or `layout` and ready inventory, run `python3 scripts/viewer.py CASE --approval PATH_TO_APPROVAL`. Append `--with-3dm` for the checked model download when requested and available. It writes `model/verified.json`, `model/scene.json`, `model/detailed.json` and `room.html`. If a valid model was already created and only the inventory needs repair, run `python3 scripts/viewer.py CASE --scene-out CASE/model/detailed-v2.json --out CASE/room-v2.html`. Use fresh output names. For a revised survey use a new decision and add `--model CASE/model-v2`.
3. If no details can be located yet, deliver the room overview with the missing categories and next measurements. For custom layouts follow [the separate build path](modeling.md). A review record alone is not a model.
4. Open the finished page. Check every ID against its image and model, test arrows and filters, and compare the scan with the model without moving the camera. Openings, photos and results require separate inspection. Report a missing image, an unsupported export, or an approximation plainly. Give the user the private HTML first, then [requested exports](export.md). Never publish their files.
