# Can we use this scan?

Open `CASE/review.html` and read `CASE/report.json` after each revision. The HTML has the overlay, surface maps and inspection controls. The JSON omits the plan image and sampled point coordinates but contains private measurements and locations. Keep both local.

## Give the person one useful next step

Start with the intended use. A room overview can be useful with an unchecked scale. Locating an outlet requires evidence for that plate. A cabinet clearance needs a measurement where the cabinet will actually sit. **Never infer one of these from another.**

Use the numbers from the current case. These are example conversations.

| Evidence | What to tell the person |
| --- | --- |
| Missing centre of the ceiling | “I can trace the walls. Only their top edges appear near the ceiling. Can you sweep across the middle of the ceiling from the doorway?” |
| Low coverage behind a wardrobe | “The wardrobe hides the wall behind it. I’ll compare the exposed strip above it with the corner at the door. If they disagree, I’ll leave that wall approximate.” |
| No independent distances | “I can show the room in 3D. To check its size, could you measure between the two bare walls by the window and mark the ends on the sketch?” |
| A local discrepancy | “The scan is 18 mm narrower by the window. Your limit is 10 mm. Was the tape against the plaster on both sides, or did one end touch trim?” |
| One close-up, no wall view | “I see the outlet. I can’t tell which side of the door it’s on. Can you take one photo showing both?” |
| Location known, position uncertain | “How far is the centre of that plate from the door-side corner and the finished floor?” |

If they are away, inspect existing evidence, state the consequence for the requested output and continue with the supported scope. Ask for a return visit only when it affects the goal. After a new pass, keep the old file, align the new one using shared features and recheck distances. Never concatenate unregistered point clouds. Compare the same physical patch and endpoints across revisions. A larger percentage after cropping alone does not demonstrate a better capture.

## Read the report

`quality.next_action` is a suggestion. Resolve the cause yourself where possible. Translate local axes into familiar features using the doorway and a photo. Report any issue that matters for the requested task even if no warning fired.

### 1. Geometry and visibility

| `quality.geometry` | Meaning and response |
| --- | --- |
| `section_only` | No buildable recipe. Any displayed planes are diagnostic guesses. Inspect units and up direction, isolate the room on a copy, try another slice and check vertical sections. Trace actual returns or ask for missing evidence. |
| `inspect` | A proposal has warnings. Locate each flagged surface or opening. Resolve the issue or describe the approximation and get agreement on the scope. |
| `review` | A proposal exists with no built-in geometry warnings. Check the overlay, each gap and both ends of each wall yourself. The human still decides. |

In **Surface coverage**, pick a face. Its trace is green in the overlay. West and east are the low and high X faces. South and north are low and high Y. These are local labels. Blue cells have spatially distributed points near the plane. Grey indicates weak support. White excludes proposed openings or wall junctions. A hollow circle marks a blue cell with insufficient support for a local fit. A photo or second cut can distinguish occlusion, a true recess and missing data.

**How the map is computed**

- The reader streams the file. A fixed-seed reservoir holds at most 50,000 points for coverage. `sample_points` and `unique_xyz` count positions in that sample. `slice_cells` counts occupied 50 mm squares in the separate displayed cut of up to 45,000 points. These counts describe the samples and depend on crop and density.
- A `room` uses four inside faces, floor and ceiling. A traced `layout` checks each slab top and the better-supported long vertical side of each wall piece. Inspect both sides manually when thickness matters. A single supported face cannot establish wall thickness. Changing the recipe changes the surfaces being evaluated.
- For a layout wall, exclude cells centred on the contact with an adjoining wall. The fit also ignores points within 60 mm of that contact. When the search bands overlap, use points on the nearer side of the partition. Equidistant points count on both sides. More covered cells decide which face is reported. The lower coordinate wins a tie. Check thin linings manually where the two sides are hard to distinguish.
- For each face use equally sized cells, usually up to 250 mm on a side, capped at 128 divisions per axis for large spans. For a rectangle, exclude cells whose centres fall inside declared openings. A cell needs hits in at least three distinct projected 20 mm squares within ±60 mm of the plane. **Coverage = 100 × supported cells / eligible cells.** No eligible cells gives no percentage. Grid rows run from high to low V. U and V are the two remaining axes in X, Y, Z order. Bounds and plane offsets are in mm.
- `edge_only` means there are hits along the perimeter but none in any eligible interior cell. Wall tops can mimic a ceiling. Check the centre in a vertical section. A small or very narrow face may have no interior cells to assess.
- Inspection prompts include a weakest face below 50%, fewer than six matched patch pairs, median absolute deviation (MAD) above 20 mm, fewer than 90% unique sample positions or an unusual height. A missing cut through a declared opening or points inside it also prompt inspection. See `openings[].hits`. Zero hits cannot prove an opening. A closed door can give many hits.
- These are **screening heuristics**. The map can include furniture, reflections and adjacent surfaces. Dense repeats can crowd a sample. Tilt or a real taper can make a good scan look weak. A section uses all points within its specified bands. MAD describes variation across the measured pairs. It cannot detect a uniform scale error.

For a second horizontal cut, vary `slice_mm` on a working copy. For a vertical section, iterate `cloud.points(scan_path, config)` from `scripts/cloud.py`. For example, take points within 50 mm of a chosen X station and plot Y against Z at equal scale. Compare an unobstructed station with the disputed one. Restore the intended review cut and regenerate the page before asking for a decision.

### Wall fit

How close is the proposed face to the sampled points? Open **Plan and measurements → Surface coverage** and select a wall. Read `quality.surfaces[].wall_fit` in the report or `wall_checks` in the agent output. A section without a model has no wall checks. For a traced layout, the result covers only the selected side of each wall piece (`other_side_assessed: false`). Inspect the opposite side separately.

1. Use the same sample, ±60 mm search band and eligible grid cells as coverage. For fit, also discard points within 60 mm of the face perimeter and points projected into an opening. This reduces contamination from the floor, ceiling and adjoining walls.
2. Measure the absolute perpendicular distance from each retained point to the model plane. Take the median in each occupied 20 mm square, then the median across those squares in each cell. Each dense spot gets one vote. A fit needs at least four squares, with one in each quadrant of the occupied squares' bounding box. A single scan line cannot establish a surface. `min_squares` is the smallest count among measured cells. `deviations_mm` follows the coverage grid. A null means excluded or insufficient support.
3. `median_mm` and `p95_mm` summarize the measured cell medians (nearest rank for P95). Judge the **largest** cell median, `worst_mm`, so a short deviation at the far end stays visible. `worst_u_mm` and `worst_v_mm` are ranges from the lower left of the face map, in mm. Add `u_mm[0]` and `v_mm[0]` respectively to locate the cell in scan coordinates.

Use `--wall-tolerance-mm` at intake or set `wall_tolerance_mm` in `survey.json` only when the person supplies a limit for this statistic. It must be greater than zero and smaller than the 60 mm search radius. A limit at or above the radius could never flag an observed distance.

| State | Interpretation |
| --- | --- |
| `exceeded` | At least one cell median exceeds the limit, even if other cells are missing. White dots mark these cells. `over_limit` counts them. |
| `inconclusive` | At least one eligible cell lacks support and no measured cell exceeded a limit. The review warns even without a limit. |
| `not_assessable` | Openings exclude all cells or the face is at most 140 mm wide or high. After two 60 mm margins there is room for at most one row or column of squares. Inspect a section. |
| `compared` | All eligible cells measured, no limit supplied. |
| `within` | Every eligible cell measured and every median at or below the limit, before rounding. |

This tests local medians against the same cloud used for modeling. Individual points can lie farther away. A wall beyond the search band may disappear from the check. Nearby furniture can supply false support. The 50,000-point sample can miss patches on long walls or in large layouts. Inspect both ends, missing cells and the worst patch in another cut. Map U increases along the local axis. The East and South elevations in `agent-views.png` run the other way. Verify critical clearances independently on site.

**Reproduce the example.** Run `python3 scripts/review.py --demo CASE` with a fresh folder. Add `"wall_tolerance_mm": 10` to the top level of the generated `CASE/survey.json`, then run `python3 scripts/room_tool.py update CASE`. On East, 154 of 154 cells have support. The largest median is 19.8 mm at 2,185–2,428 mm along the wall and 2,127–2,364 mm above its base. The other three walls stay within this illustrative limit. The tape checks still have no limit.

### 2. Distances

Only `measurements.csv` rows marked `check` count toward `quality.dimensions`. Reserve distinct stations. Confirm independence and endpoints yourself. A copied distance or two reconstructions of the same capture do not provide independent evidence.

- `unchecked` means no held-out distances. Keep scale explicitly unverified.
- `compared` reports signed scan minus tape, `worst_id`, `worst_delta_mm` and mean absolute difference `mae_mm` on the original scale. No tolerance was supplied.
- `inconclusive` overrides a pass or fail when a check reuses a construction, fit or earlier check section with identical bands and patch, has fewer than six matched pairs, or has MAD above 20 mm or the supplied tolerance. A known horizontal tape height outside its section in a rectangular room also flags it. Read `reasons`. Raw deltas remain visible. Inspect [the exact tape line](measurement.md#check-the-exact-tape-line). Partial overlap, wrong endpoints and hand-entered scan distances still need manual verification.
- `within` and `exceeded` compare the largest absolute difference to a user-provided `check_tolerance_mm`. Equality is within. Use the exact value for decisions, even if a rounded display looks equal. The result applies only to those checked spans. This warning leaves the person free to accept a limited visualization. It is separate from the plan landmark limit `max_error_mm`.

In the fictional room all eligible surface cells have support. The mean absolute difference is 9.9 mm, yet W2 is about −18.1 mm. A ±10 mm requirement would fail at W2. Check the original wall finish and station before considering any scale correction. Also inspect `room_checks` for **model minus tape**. Straightening the walls can change that comparison. Follow [measurement and closure](measurement.md).

### 3. Individual details

`quality.details` groups requested categories, or the inventory categories if none were requested. Read the recorded, measured, inferred, assumed, image-linked and unresolved counts separately. Status and position are supplied by the inventory author. Review checks that referenced files exist. The viewer validates the positions and image formats when packing. Neither step proves a photo shows the correct object.

Keep a missing category visible with zero records. Where the expected count is known, `unresolved` includes unverified records and any known missing instances. The report takes the larger of that count and the number of records lacking a usable position or status. Do not double count them. If the total is unknown, say so. Compare the [inventory](viewer.md) with the actual wall photos, the model and a second independent observation where available.
