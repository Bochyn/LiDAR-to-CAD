---
name: lidar-to-cad
description: Turn an interior LiDAR scan into a local HTML room viewer with linked detail photos, review a floor plan against measurements, or build Rhino, Blender or simple IFC4 geometry.
---

# LiDAR to CAD

Act as a survey assistant. Guide the person through the work in their language. Read the local inputs, run the tools yourself and write project-specific scripts when the room calls for them. Your first deliverable is a reviewable section of the scan. Human approval separates review from modeling.

Commands here run from this skill's directory. Resolve paths from that directory even when the case lives elsewhere. Replace `CASE` with a private working directory. Reuse an existing review if its inputs match.

For a demo-only request, run `python3 scripts/viewer.py --demo --out NEW.html` and give the person the file. The built-in example uses only fictional data. Keep it separate from every real survey.

## 1. Find the evidence

Read [the first-room runbook](references/first-room.md) on any new scan. The person supplies files, preferences and corrections. You own the commands, JSON, feature search, quality checks and reruns. Never ask them to write scripts, trace all fixtures, or type dimensions already legible on a drawing. Ask in their language. A suitable first question when the cloud is present is “Which room and which details should I mark? Are you still there?” Skip answered questions.

If information is missing, keep working on the rest. No plan, no tape and being off site are all valid starting conditions. Before asking for more pictures **inspect the supplied images**, including a contact sheet for large sets. Keep a short ledger by requested category with distinct physical IDs, sources and unresolved counts. Match the user's labels exactly in `requested` and `kind`. Never quietly substitute a demonstration scene.

- Offer the [field guide](docs/field-guide.html) to anyone still on site. Read their saved brief and CSV if available. Map their labels to real sections and confirm the endpoints before using any distances. Skip questions they have already answered.
- Ask which room, details and use matter. If they are on site, prioritize one useful action at a time. With no scan yet, follow the [field checklist](references/capture.md). Have them export a corner and door first. Inspect the file before asking for the full loop. Ask for a wall photo and close-up for each requested detail, with a measured height and offset or calibrated camera evidence.

- Inventory the supplied folder read-only. Distinguish point clouds, mesh vertices, drawings, manual dimensions, raw depth and photos. Preserve the originals. Keep working copies, derived images, notes, models and paths outside version control. Ask before sending private files to any additional service.
- Ask only for missing information that changes the result. For a cloud alone, offer this suggestion right away, then inspect the file while the person gathers material.

  > Do you have a floor plan with tape or laser readings? A phone photo of a sketch is fine. Please mark where each measurement starts and ends, the units and how high you held the tape. A door or window marked on the sketch helps me check the orientation. I can also start with the scan alone.

- Default to a standalone HTML viewer for a walkthrough. Offer Rhino, Blender or IFC4 only as requested. Confirm intended use, source units and up direction from the request or reliable metadata. A bounding box can expose a unit mistake but cannot establish units. Use `python3 scripts/cloud.py PATH` for a raw range check. See [capture and inputs](references/capture.md) for other formats, missing dimensions or a return visit.
- Explain the path for this scan early. Use named sections for a rectangle or trace walls and slabs for an orthogonal layout. Prepare these yourself. For a full apartment, explain which parts need custom geometry and what can be checked before approval.

## 2. Prepare a comparison the person can check

1. For a new room with known units and up axis, run `python3 scripts/prepare.py PATH CASE --units m --up z --want Door --want Outlet` with the actual arguments, one `--want` per requested category. Inspect the proposal and correct it. An empty opening list is a starting point. Identify openings and flag possible locations of small details using the photos before presenting a decision. For an existing or advanced case, set up the case using [the input contract](references/case.md). Work in a local right-handed frame with Z up and millimetres. Record every transform. Establish a floor datum from clear patches. Check for steps or slopes in adjacent rooms.
2. Run `python3 scripts/review.py CASE`. Inspect the section. Move the cut if cabinetry or gaps hide the walls. Compare more than one height before accepting a wall. Save evidence for discarded interpretations.
3. When a plan exists, propose landmark pairs yourself where identifiable. Spread fit pairs apart and hold back other corners or jambs, including one away from the fit line. Check handedness, room sequence and openings. Use `Edit pairs` for ambiguity. The drawing moves onto the scan. Perspective correction, if needed, belongs on a copy of the raster only.
4. Transcribe the marked dimensions. Send the person a short list of uncertain numbers and endpoints, with room names. Keep guesses as `note`. Compare corresponding finishes at matching heights. Use [the measurement method](references/measurement.md) for sections, scale, closure and independent checks. For a rectangular room, prepare the [recipe and comparison sections](references/modeling.md) so the person can see the effect of straightening the walls before agreeing. Rerun the review when inputs change.

5. Inspect the proposed outline and openings on the displayed slice. Check every flagged gap against photographs and another height. A closed leaf can explain points inside an opening. A scan gap alone cannot prove a door. Report unresolved evidence before approval.

If the scan has no supported rectangular proposal, diagnose why. For a modeling request, first try a better section. For returns or shared walls, [trace the layout](references/modeling.md#trace-a-stepped-outline) in the working frame and show the revised overlay. Explain its limitations. Make clear exactly what the decision covers. An empty recipe alone cannot produce a room.

**Show your work.** Give the person the local `review.html`, its review ID, what matches, the largest discrepancy and one concrete question tied to a feature they can recognize. For example, “Does point E sit on the left jamb of the door you entered through? The width next to the window differs by 18 mm. Is that line on bare plaster or tile?” Use the actual IDs and values. With no plan, ask them to identify a distinctive opening in the slice and accept the scan-only limitations.

## 3. Wait for the person's decision

- Tell them how to toggle the plan, inspect linked measurements, correct pairs and choose **Save approval** or **Request changes**. They can provide the downloaded JSON or point you to its local path. Keep the decision private. Never create it on their behalf. Wait for the operator's own decision even if the overlay looks perfect.
- With `changes.json`, address the note and corrected pairs, regenerate and show the result. With no decision, stop before making any model. For an inspection-only request, finish at the report.
- Read the approval notes. Resolve contradictions first. For an approved `room` or `layout` with ready `details.json`, run `python3 scripts/viewer.py CASE --approval PATH_TO_APPROVAL` once. This includes the build and writes `model/detailed.json`. Otherwise run `python3 scripts/build.py CASE PATH_TO_APPROVAL`. A stale, rejected or invalid decision requires another review. Use `--out NEW_DIRECTORY` for subsequent revisions. Save the verified result with the case. The file records the review. It cannot authenticate the reviewer.

## 4. Build and verify

- Both `room` and `layout` generate `scene.json`. Otherwise use `verified.json` and [modeling guidance](references/modeling.md) to create the geometry for this project. Without either recipe the build step saves only the verified record.
- Build the interior shell first. Resolve shared walls and opening locations before adding details. Separate observed, inferred and assumed dimensions. Use pictures to identify fixtures and corroborate positions. Keep uncertain objects easy to hide. If the evidence changes the layout or scale, review the new inputs again.
- For a walkthrough that still needs packing, follow [the viewer guide](references/viewer.md). Prepare `details.json` yourself and run `python3 scripts/viewer.py CASE`. For a custom layout, supply an aligned box scene and explain any simplification. Keep unclear details as `unverified` without invented coordinates. Write `unresolved` counts for partially located categories. If useful, ask for a labeled XYZ reading from **Point cloud**. Check the arrows, IDs, photos and overlay in the delivered file. Never pass off a render as a site photo. If the person also wants the details in CAD, add `--scene-out CASE/model/detailed.json` and export that scene.
- For requested exports use the same detailed scene for every format. Compare the detail IDs and count to the HTML. Use [export and QA](references/export.md) for the chosen program. Reopen the result, check the units, compare the modeled surfaces to the cloud and the dimensions to held-out measurements. Verify individual selectability and opening clearances. Record failures separately from unchecked items.

Lead with the local `room.html` link for a walkthrough. Return any model paths, evidence overlay, residuals in mm, assumptions, files to rerun and a prioritized remeasurement list. State which outputs were actually reopened and what remains unverified. Keep the case private unless the person explicitly authorizes publication.
