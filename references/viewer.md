# Give the person a room they can explore

Deliver a single `room.html`. The browser draws the measured shell and an aligned subset of the original points. Selecting an item changes the camera, reference photo, target, dimensions and notes. One physical frame can have several photos. The viewer also accepts a radiator, a vent, a crack or another category the person asks about.

## Prepare the evidence

1. Ask which items matter before the person leaves. Give the room and each physical item a stable ID. Try to locate a door, window and one small fitting first. Ask for the full wall, then a close-up. Reuse an existing image if it shows several items.
2. From registered photos, use the [camera checks](modeling.md#a-real-apartment) to estimate the wall and point. For ordinary photos, first match the room, wall, nearest corner and jamb. Mark that wall on the plan. Ask for the distance along the finished face to the target and its height above the local floor. A pixel alone gives no depth. A repeated texture can match the wrong outlet.
3. Put upright JPEG/PNG copies in `CASE/photos/`. Check each crop for sensitive material and remove metadata locally. Convert HEIC using an available local image tool. The packer rejects common EXIF blocks and limits each file to 5 MB and all images to 60 MB. It cannot certify anonymization. Resize to the detail needed. Never commit a case, its page or the originals.
4. Write `CASE/details.json` yourself. Show the person ambiguous matches. A missing photo is allowed. A location with some visual support but no reliable measurement gets `unverified` and no solids. If you cannot even place the item approximately, keep it in a separate missing-evidence list. Keep it out of the model.

## Smallest useful inventory

```json
{
  "title": "Kitchen",
  "items": [
    {
      "id": "G01",
      "kind": "Outlet",
      "name": "Beside the entrance",
      "wall": "south",
      "offset_mm": 1740,
      "height_mm": 320,
      "status": "measured",
      "dimensions_mm": {"Centre above floor": 320, "From west corner": 1740},
      "note": "The owner measured the centre of one double plate from the west corner.",
      "photos": [{"file": "entry.jpg", "point": [0.61, 0.72]}]
    }
  ]
}
```

Replace the example numbers and image. Use the same ID in the plan notes, evidence and output. See the [complete fictional example](../examples/room/details.json).

- `id` is unique, up to 31 characters. Use letters, digits, dot, underscore or hyphen. Start with a letter, digit or underscore. `name`, `kind` and `note` are plain text. The menu groups items by `kind` verbatim and counts records, including unverified ones. List confirmed counts separately.
- `status` is `measured`, `inferred`, `assumed` or `unverified`. Describe the evidence and exceptions in `note`. Record the source of each dimension when it differs from the overall status. `dimensions_mm` contains the label and number for each reading you want shown.
- For a room recipe, use `wall` with `offset_mm` and `height_mm` to put the target on its interior face. On north and south, measure from the **west** end in +X. On east and west, measure from the **south** end in +Y. Height starts at this room's floor. Confirm the end of the tape on a drawing. Left and right change with the camera.
- Alternatively use `at_mm: [x,y,z]` in the reviewed local frame. Keep `wall` for a useful initial camera direction. Use this method for a custom scene. Positions must be inside or within 100 mm of the shell bounds.
- `photos` is an ordered list. Use a simple filename without directories. `point` is optional and normalized from top left in the **upright copy**, `[pixel_x / width, pixel_y / height]`. It places the crosshair in this photo only. Omit the target when you have only context. Never manufacture a photo of a missing detail.
- Optional `parts` are absolute solid boxes in mm, each `[xmin,ymin,zmin,xmax,ymax,zmax]`. They add geometry to the marker. Only model supported parts. Give assumed depths and simplifications explicitly in the note. Keep the provided `scene.json` free of duplicate copies of those same parts. Each new part gets its own ID, layer and provenance.
- Omit `synthetic` for a real survey. The bundled fixture sets it to `true` so the page labels all its images as renders.

## Build and inspect

After the person reviews the alignment, run `build.py` as described in the skill. Keep `verified.json` and `scene.json` together in `CASE/model/`. For a custom layout, prepare the [box scene](export.md) with the same review ID. An irregular room may need a separate simplified representation for this viewer. Label that approximation. The viewer reads the JSON scene directly.

```sh
python3 scripts/viewer.py CASE
```

Use `--model CASE/model-v2 --out CASE/room-v2.html` for a revision. Add `--scene-out CASE/model/detailed.json` on the same invocation if you also want the shell and details together for [CAD export](export.md). Output filenames must be new.

The helper checks the review ID, rechecks the decision and verifies input hashes. The decision covers the survey inputs. The inventory, photos and later geometry still need inspection. Rebuild the review after changes to the scan, plan, measurements or survey. Ask the person to check changed details.

Open the finished file locally. Check both arrows, a group filter, the photo target, zoom, plan and the cloud slider at a fixed camera angle. Compare one opening and one small fixture with the source files. Look for wrong sides, duplicate frames and targets hidden by the crop. Verify the count against the inventory. List missing evidence and any views you could not check.

The page keeps up to 120,000 points within 50 mm of the scene bounds or inside them. It uses byte RGB from PLY when available and a uniform tint otherwise. The 3D view cuts away the ceiling and nearby exterior faces for visibility. The plan uses a horizontal section around 1,200 mm, lower in a short space. The photo and 3D views share a target. Their camera angles can differ. Keep the full cloud for measurement.

## Reproduce the fictional views

`examples/room/render.py` is optional Blender source for the seven bundled reference images. From the repository root, render to a fresh directory with

```sh
blender --background --factory-startup --disable-autoexec --python-exit-code 1 --python examples/room/render.py -- work-rendered
```

The captured scene is fictional. Rendered furnishings illustrate context, while the reviewable model includes the shell and the listed detail solids.
