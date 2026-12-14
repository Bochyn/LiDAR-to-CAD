# From the first file to the walkthrough

Use the person's language. Keep one working directory per scan outside this repository. Leave the originals untouched.

## On receipt

1. Inspect the file contents and raw bounds (`python3 scripts/cloud.py PATH`). Confirm source units and up direction. A file extension does not establish either. A mesh needs a genuine point cloud export or a separately documented surface sampling step. If the person only has a mesh, explain how to obtain a cloud and what accuracy is lost.
2. Ask which room, details and use matter. One question at a time. If still on site, prioritize anything that would require another visit. Use [the capture guide](capture.md). Offer a marked sketch and measurements. Proceed with available data.
3. For one room run `python3 scripts/prepare.py PATH CASE --units m --up z --want Door --want Outlet` with the confirmed units, axis and labels. Quote paths and multiword categories. Use a fresh CASE. The command creates a copy of the cloud, `survey.json`, `photos/`, `details.json`, `report.json` and `review.html`. No packages are required. Reuse an existing case with `python3 scripts/review.py CASE`.

## Answer before asking for approval

Open `report.json` and `review.html`. Follow [scan quality](quality.md) to check geometry, independent distances and item evidence separately. A stated scan-to-tape limit goes in `--tolerance-mm` when preparing a new case or `check_tolerance_mm` when revising it. Without a stated limit, report the differences and leave the limit unset.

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

## Decision and delivery

1. Run `python3 scripts/review.py CASE` after any survey edits. Show the person the current page and ID. Ask them to verify a recognizable opening and the most uncertain span. Wait for their downloaded `approval.json`. A revision request requires correction and a new review. Never manufacture a decision.
2. With a reviewed `room` or `layout` and ready inventory, run `python3 scripts/viewer.py CASE --approval PATH_TO_APPROVAL`. It writes `model/verified.json`, `model/scene.json`, `model/detailed.json` and `room.html`. If a valid model was already created and only the inventory needs repair, run `python3 scripts/viewer.py CASE --scene-out CASE/model/detailed-v2.json --out CASE/room-v2.html`. Use fresh output names. For a revised survey use a new decision and add `--model CASE/model-v2`.
3. If no details can be located yet, deliver the room overview with the missing categories and next measurements. For custom layouts follow [the separate build path](modeling.md). A review record alone is not a model.
4. Open the finished page. Check every ID against its image and model, test arrows and filters, and compare the scan with the model without moving the camera. Openings, photos and results require separate inspection. Report a missing image, an unsupported export, or an approximation plainly. Give the user the private HTML first, then [requested exports](export.md). Never publish their files.
