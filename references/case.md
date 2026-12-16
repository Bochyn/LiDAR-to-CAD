# Input contract

Use a new private directory per case or revision. The commands in this repo use **CASE** as a placeholder for that directory. The agent prepares these files. The person can start with the original scan and a sketch.

| Local file | Contents |
| --- | --- |
| `scan.ply` or `scan.xyz` | Exactly one. PLY with vertex element first, scalar properties including x/y/z, ASCII or binary either endian. XYZ is plain whitespace, one point per line, extra columns ignored. |
| `survey.json` | Explicit units, up axis and horizontal cut. All distances in this file are in mm except the raw scan unit declaration and plan pixels. |
| `plan.png` or `plan.jpg` | Optional. A single flat image. Normalize EXIF orientation before picking points. The built-in reader also accepts `plan.jpeg`. |
| `measurements.csv` | Optional tape or laser measurements and their roles. |

Prepare an upright, metadata-free copy of the plan locally. The review accepts a JPEG or PNG of at most 15 MB, rejects common EXIF and XMP blocks and checks the signature. Verify the pixel coordinates after conversion.

Inspect the raw extents first with `python3 scripts/cloud.py CASE/scan.ply`. A minimal `survey.json` for a Z-up cloud in metres with the floor at Z = 0 is

```json
{"units":"m","up":"z","slice_mm":[1050,1350]}
```

Run `python3 scripts/review.py CASE`. Open `CASE/review.html` locally. The script refreshes that page and `report.json`. Keep original files separate from those two generated names. Neither a server nor package installation is needed. The [worked input](../examples/room/survey.json) includes optional features.

## Coordinate frame

1. Convert source coordinates to mm using `units`, one of `mm`, `cm`, `m`, `in`, `ft`.
2. Set `up` to `z` for (X,Y,Z), `y` for (X,−Z,Y), or `x` for (Y,Z,X).
3. Subtract optional `origin_mm` after that axis change. For a floor at Z = −1350 mm, use `[0,0,-1350]`.
4. Apply optional `yaw_deg` counterclockwise about +Z. This rotates the coordinate frame rigidly. Record any leveling done before these steps. The section includes the lower height and excludes the upper height of `slice_mm`.

The preview samples at most 45,000 points from the cut. Opposing sections use all points in their specified bands, including heights outside the cut. Coverage and wall fit share a separate sample of up to 50,000 points. A noisy outlier can stretch the preview. Inspect and, if justified, crop a working copy.

## Scan review

Both `prepare.py` and `review.py` write `report.json` and `review.html`. See [scan quality](quality.md) for the diagnostic map and exact interpretation of `quality`. Keep versions before rerunning a review.

For a stated [wall fit](quality.md#wall-fit) limit, set `wall_tolerance_mm` in `survey.json` to a number strictly between 0 and 60, or pass `--wall-tolerance-mm` at intake. Omit it otherwise. Regenerate the review after changes. `wall_checks` in the agent output and `verified.json` records each assessed face and the location of its largest local median.

If the person specifies a maximum absolute difference between scan and independent tape readings, add `check_tolerance_mm` as a positive JSON number in `survey.json`. The equivalent option in `prepare.py` is `--tolerance-mm`. Leave it out if unknown. An exceeded limit or insufficient support for a control warns in both review and viewer. The build records `dimension_check` in `verified.json` alongside the raw comparison. A changed limit requires a fresh review. Treat a visualization accepted with an unresolved discrepancy as approximate.

## Plan review

Leave `anchors` out for a manual start. For agent-selected correspondences, each item has `id`, `role` (`fit` or `check`), `plan_px` ([right, down] from top left in original image pixels) and `scan_mm` ([X,Y] in the local frame). Pick the same inside corners on both, never the outer wall on one side and plaster on the other.

**Edit pairs** shows the two surfaces separately. Pick on the drawing first, then in the scan. Use two distant fit pairs and at least one check away from that line on the corresponding side. Switch to **Overlay**. Wheel or use +/− to zoom, drag to pan, and fade the plan. Look especially at asymmetric features such as a door next to one corner. A third collinear point cannot detect a reflection. For more than two fits the page uses a least-squares similarity. It permits translation, rotation and uniform drawing scale. It leaves the cloud untouched.

`max_error_mm` is an optional project limit on **landmark offsets**. When provided, any point above the limit blocks approval. The example uses 35 mm solely for its fictional drawing. Without a limit the reviewer judges the offsets. Allow for the image resolution and landmark picking uncertainty. Never increase a limit merely to get approval.

During collection the person sends evidence and corrections in chat. To show the decision at the end, inspect the current view and run `python3 scripts/room_tool.py update "CASE" --request-confirmation` on those same inputs. For a standalone alignment review use `python3 scripts/review.py CASE --request-confirmation` after the initial review. A regular update hides the decision again. This step only invites a human decision.

**Save corrections** downloads `changes.json` with notes and current pairs. Correct the inputs and review again. **Save confirmation** downloads `approval.json` after both confirmations. The file records the selected pairs, review mode, notes and a SHA-256 digest of the named inputs. A scan-only case has no plan transform. The digest catches stale inputs. It cannot verify a person's identity or enforce which file they chose to approve. The operator must supply the actual decision.

`python3 scripts/build.py CASE PATH_TO_APPROVAL` rechecks the digest, mode, fit and checks and writes `CASE/model/verified.json`. The 2×3 transform maps [u,v,1] to [X,Y] in mm. Subsequent 3D geometry uses the scan frame. Use a new `--out` directory for another run. A changed opening or measurement needs a new review. See [measurements](measurement.md) and [the optional room recipe](modeling.md).
