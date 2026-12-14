# Export and handoff

**Download 3D** saves a GLB in metres with Y up. It includes every modeled solid in the home, regardless of camera position. It omits photos, survey notes and points. The review snapshot is provisional. For a scan without a proposed shell, **Scan sample** saves the sampled points in local millimetres as binary PLY. Keep either file private.

For a checked Rhino file, use a local Python interpreter with `rhino3dm` and add `--with-3dm` to the final `viewer.py` command. The person clicks **3DM** next to **Download 3D** in the finished page. The archive is embedded in the HTML and has the same detailed solids and layer names. No network or Rhino installation is needed for downloading. Keep the file private.

Check availability before the build. If the dependency is unavailable, deliver the HTML with its GLB and explain that the Rhino file needs rhino3dm. If a verified model already exists, make a fresh page with `python3 scripts/viewer.py "CASE" --with-3dm --out "CASE/room-with-model.html"` using the same model folder. Never substitute a different scan or a sample CAD file.

The three writers consume the same reviewed `scene.json`. They also work with agent-generated files following this contract. The writers check geometry and provenance. The earlier review step establishes human consent.

```json
{
  "schema": 1,
  "units": "mm",
  "review_id": "replace-with-the-verified-input-digest",
  "objects": [
    {
      "id": "Wall-01",
      "layer": "Walls",
      "status": "inferred",
      "evidence": "Two finish planes measured at W1. Thickness assumed.",
      "min": [0,0,0],
      "max": [4800,140,2600]
    }
  ]
}
```

Use local, axis-aligned boxes with finite millimetre bounds. Names are unique ignoring case, up to 63 UTF-8 bytes. Start with a letter or digit and use letters, digits, spaces, dots, underscores or hyphens. Status is `measured`, `inferred` or `assumed`. Limits for these helpers are ±1 km and a minimum 0.1 mm per axis. These are file checks, unrelated to survey accuracy.

## Rhino 8 file

Use a Python environment containing `rhino3dm`. Verified with rhino3dm 8.35 and 9.2. On macOS or Linux, run these commands from the repository root to install the dependency in a project environment and export the example.

```sh
python3 -m venv .venv
.venv/bin/python -m pip install rhino3dm==8.35.0
.venv/bin/python scripts/export_rhino.py work/demo/model/scene.json work/demo/model/room.3dm
```

On Windows use the environment's `Scripts/python.exe`. A local Rhino installation is optional for the writer. It creates named closed Breps on layers in a millimetre document, then reads them back using rhino3dm.

## Blender

Use the Blender executable. Tested with Blender 5.3.1. On macOS replace `blender` with `/Applications/Blender.app/Contents/MacOS/Blender` if necessary. No add-on is required.

```sh
blender --background --factory-startup --disable-autoexec --python-exit-code 1 --python scripts/export_blender.py -- work/demo/model/scene.json work/demo/model/room.blend
```

Run in a separate process. This creates a fresh scene with one metre per Blender unit, displays mm, uses one mesh per solid and maps layers to collections. It reopens the file in Blender and checks world-space geometry.

## Verify the handoff

- Both writers require a new path in an existing folder. Use a new filename per revision. In the demo expect 10 objects in Walls and Slabs, with an open door and a window gap.
- Recheck units, IDs, layer membership, solid closure, world bounds and `lidar_to_cad.*` attributes after reopening. The helpers check these against the scene file. For custom geometry, supply equivalent checks.
- Inspect an overhead view and cuts at the openings. Check shared walls for duplicate solids, confirm clear dimensions and compare a representative set of modeled faces with the points. Record coverage and outliers. Check important features against independent measurements. Separate file fidelity, model-to-scan distance and physical accuracy.
- Report uncertainties, which views were inspected, and the next few measurements that would change the result. Review metadata and identifying geometry before any public release.

## Other formats

If the person asks for another format, check which app will open it. Look for an installed local writer and a reader that can verify the result. Say what will transfer, including any loss of editable solids, layers or measurements. Use a copy of the approved scene and a new filename. Reopen the result and compare units, orientation, object count and at least one known span with the original. If you cannot verify it, explain the limitation and keep the existing downloads available. Never upload a private scan to a converter without permission.

## Simple IFC4

For a coordination file use a separate Python environment. Verified with Python 3.12 and IfcOpenShell 0.9.0.post1. Keep the HTML usable even when an optional exporter is unavailable.

```sh
python3 -m venv .ifc
.ifc/bin/python -m pip install ifcopenshell==0.9.0.post1
.ifc/bin/python scripts/export_ifc.py CASE/model/detailed.json CASE/room.ifc
```

On Windows use `.ifc\Scripts\python.exe`. Substitute `scene.json` to export only the shell. The file contains a single site, building and storey, millimetre project units and separate extruded solids. Layers `Walls` and `Slabs` become `IfcWall` and `IfcSlab`. Other solids use `IfcBuildingElementProxy`. A marker without a solid stays in the HTML. Per-part evidence and review IDs are in `LiDAR_to_CAD`. Gaps are modeled by splitting panels. This is a geometric exchange model without parametric doors, window families or opening relationships. The writer reopens IFC4, triangulates the exported products and checks placement, dimensions, volume, classification, containment and properties before publishing a new file.
