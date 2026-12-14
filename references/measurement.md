# Which dimensions can we trust?

Separate three questions. Does the sketch line up with the scan? Does the scan agree with the tape? Does the model follow the surfaces we chose? Record the evidence for each. A near-zero error on two landmarks used to place an image says little about a wall in another room.

## Measurements

Use a UTF-8 comma-separated table with decimal points. A minimal, independently runnable table looks like this.

```csv
id,role,from,to,height_mm,tape_mm,scan_mm
A,fit,west plaster,east plaster,1200,4000,3970
B,check,north jamb,south plaster,1200,3000,3002
C,note,local floor,sill,,900,
```

`id` is unique. `role` is `fit`, `check` or `note`. Record both endpoints and their height where known. Use `note` for unconfirmed readings, long-obscured faces, uncertain endpoints or a separate vertical control. A note can omit a value. Include all seven headers when handing data to another person. The calculator requires id, role, tape_mm and scan_mm.

**Two ways to supply a scan distance**

- Enter an independently measured `scan_mm` and document the section you used. Run `python3 scripts/check_scale.py PATH_TO_FILLED_CSV` for a standalone comparison.
- Leave `scan_mm` empty and add a matching `id` to `survey.json` → `sections`. Run `python3 scripts/review.py CASE` to measure the cloud and calculate the comparison in one pass. See [the demo table](../examples/room/measurements.csv). The standalone CSV command cannot fill in a point-cloud measurement.

## Opposing patches

Inspect the scan, then set the windows. For a width in X around 4.8 m, with walls near 0 and 4,800 mm, an example section is

```json
{"id":"W1","axis":"x","faces_mm":[-50,50,4750,4850],"patch_mm":[300,1500,1000,1400],"cell_mm":200,"min_points":4}
```

The axis is the measurement direction. Choose a local frame perpendicular to the wall pair. For a nonparallel room, use separate stations and record the direction. Each `faces_mm` interval brackets the surface on one end. Widen it temporarily to check whether a result follows the search boundary. Exclude trim, openings and furniture where the tape did not touch them.

| Axis | First two patch bounds | Last two patch bounds |
| --- | --- | --- |
| x | Y interval | Z interval |
| y | X interval | Z interval |
| z | X interval | Y interval |

Cells start at the lower patch limits. Each supported pair needs `min_points` on each face. Defaults are 200 mm cells and four points per side. Adjust for scan density and inspect the support. The distance is the median of the per-cell differences between opposing face medians. `mad_mm` is the median absolute deviation of those differences. It describes local variation. One pair alone tells you very little. Recut low-support fields or mark them for a return visit. The review links each section ID to its approximate centre in plan.

## Check the exact tape line

Suppose a person measured across X, 500 mm in from the high-Y wall, at 1,200 mm above the floor. The starter's X spans almost the entire wall. It can hide a local step of several centimetres.

1. Locate the high-Y **inside** face, subtract 500 mm and add 1,200 mm to the floor datum. For Y = 2,000 mm and floor Z = 0, the target station is Y = 1,500 mm, Z = 1,200 mm.
2. As the agent, create a separate section ID such as `X50` in `survey.json`. Reuse the confirmed X face bands. Start with a clear local window, for example `"patch_mm":[1350,1650,1100,1300]`. Pick a cell size supported by the actual point density. Check both endpoints for an obstruction or change of finish. Use the same ID in the CSV and add it to `room.checks` for a separate model comparison.
3. Inspect support at this station before reporting tolerance. Six supported pairs is a screening threshold. A single pair gives zero MAD by construction. Do not decrease cell size, widen the patch past a step or shift the line just to pass. If a patch is empty, the section reader stops. Record that failure, remove the unsupported section from the recipe and `room.checks`, move the reading to `note` with a blank `scan_mm`, then rerun the rest.
4. For weak evidence keep the raw difference and explain why it is inconclusive. Ask for one focused pass over both endpoints if the person is there. Never claim that a nearby line validates this one.

## Scale and closure

1. Decide which distinct measurements to hold out **before fitting**. Include long spans in several rooms and both directions, plus an independent height check where possible. Avoid counting repeated sections on the same tape line as separate observations.
2. Fit one multiplier `k = sum(scan × tape) / sum(scan²)` on fit rows. Compare `scan − tape` with `k × scan − tape` on check rows only. Inspect signed differences, the worst case and mean absolute error in mm. With no check rows, any improvement is unverified.
3. The included tools retain scale 1. If independent checks support changing it beyond measurement uncertainty, present both options. With the person's agreement, apply a single documented transform about a known origin on a working copy, update all dependent coordinates, and repeat review. Beware of applying it twice.
4. Check whether room widths plus wall thicknesses close across a shared line. A negative inferred thickness calls for new endpoints. A local mismatch suggests checking finishes, drift or different measurement stations before rescaling everything.

For every important discrepancy record the location, both values, signed difference, source, probable cause and action. Keep scale evidence from one capture distinct from a genuinely independent measurement. Two clouds made from that same walk can inherit the same drift.
