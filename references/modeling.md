# From an approved review to a model

## One rectangular room

The [worked recipe](../examples/room/survey.json) adds an optional `room` object. Choose section IDs for `x`, `y` and `z` that actually span the same room. The builder uses the median low and high faces from each set of supported patches as interior bounds. Their difference may differ slightly from the median of pairwise distances used in the audit. Review the full spread before choosing representative planes.

- `wall_mm` extends **outward** from each interior face. `slab_mm` extends below the floor. Both must be positive. The slab spans the clear interior footprint. These depths are assumptions.
- Use `checks` to name additional section IDs that span the same faces at other locations. For each, the review shows the proposed clear span minus the observed span. A corresponding tape row marked `check` adds a second comparison. The differences are also stored in `room_checks` in the report and verified record. Do not mix spans from different rooms or re-use the sections that set the geometry.
- `openings` lists optional cutouts with unique IDs. South and north mean low Y and high Y, measured in +X from the west interior face. West and east mean low X and high X, measured in +Y from the south interior face. These are local labels, unrelated to geographic north.
- `at_mm` is the offset to the first jamb. `width_mm` is the clear width. `bottom_mm` and `top_mm` are heights above this room's floor. `evidence` explains the source. Gaps must stay inside the wall and cannot overlap along its length.
- Wall segments stop at the openings. The recipe builds a slab, reveals as the ends of the wall pieces, lintels and walls below windows. Door leaves, frames and actual glazing need additional geometry.

A recipe is a modeling decision, never a fallback for an unknown layout. If a datum or dimension is missing, make a revised review with the added evidence or continue to the project-specific path with limitations recorded.

## A real apartment

Use this path when several rooms share walls or a simple box will erase observed geometry. A case without `room` produces `verified.json` alone. Keep new generators under the private case. Save versioned intermediate files for each pass.

1. **Frame and evidence.** Read the verified review ID, notes, transforms and residuals. Use the approved transform for drawing references. Sample the cloud at several heights. Fit planes on clear regions, test normals, keep skewed corners where supported and identify low-support edges. Use the local floor under each detail. Keep a separate visible or toggleable source layer.
2. **Footprint.** Trace measured interior faces into closed room boundaries. Distinguish shared partitions from perimeter walls. For each adjacent pair, resolve both finishes and form one partition. Verify continuous spans, widths at each end and diagonals. An unseen exterior face has unknown depth. Use surfaces or label placeholder depths explicitly.
3. **Openings.** Inspect the same location below, through and above the suspected gap. Obtain jamb, sill, head and reveal positions. Check the door swing against a photo. Model gaps in the wall and verify them with a section. Keep leaves, handles, glass and sills independently selectable. A side view is particularly useful for sill projections.
4. **Details when requested.** Match a fixture across two or more views. With registered camera poses, intrinsics and depth, map pixels into the depth frame, reject low-confidence samples, back-project and transform to the survey frame. Account for camera conventions and depth type. Check both the spread between estimates and their distance from the modeled wall. Two close estimates can both be off the wall. Without metric support keep a labeled candidate. Count one physical frame once.
5. **Evidence record.** Give each component a stable ID and room, class, source references, confidence and assumptions. Use `measured` for a direct reading, `inferred` for a geometric interpretation and `assumed` for an explicit placeholder. Record distinct statuses per dimension when a part mixes sources. Exclude unresolved candidates from confirmed counts.

Use the built-in box exporters for compatible parts only. For irregular geometry use project-specific native solids or mesh generators. Keep the same IDs and evidence in both targets. In Rhino group related pieces, retain curves and use separate layers for reference, construction and uncertainty. In Blender use collections, independent meshes and transforms in metres. Never silently flatten a curve into a rectangle. Document tessellation tolerance when meshing a curved profile.

## Photographs and video

Treat unregistered footage as visual evidence. If reconstructing additional points, check parallax, camera paths, scale and withheld matches in each segment. Reject impossible camera positions and repeated-texture mismatches. Keep any unverified segment separate, including one with a small reprojection error. Avoid using the same measurements for both registration and independent validation.

## Inspect openings before accepting a room

The review draws the proposed inside faces and opening widths. It counts points on the displayed horizontal sample within 15 mm of a face, excluding 50 mm at each jamb. A narrow opening or a cut extending beyond its vertical range is marked unchecked. These bands are diagnostic choices. Check the full cloud at several heights. A closed door, a pane of glass and an incorrectly placed opening can all produce hits. Empty scan space can be missing data. Compare a photo and a measured jamb offset before deciding.
