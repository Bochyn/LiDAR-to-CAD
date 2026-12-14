"""Export a reviewed scene JSON to a Rhino .3dm file of separate solids.

Usage:
    python3 scripts/export_rhino.py SCENE.json OUTPUT.3dm

Requires rhino3dm (tested with 8.35 and 9.2). Units are millimetres. Every scene object
becomes one closed box polysurface (Brep) on a layer named after its "layer",
with the object ID as its name and provenance stored as user text.
The model is reopened and checked before OUTPUT.3dm is created; an existing
OUTPUT.3dm is never overwritten.
"""

from __future__ import annotations

import argparse
import base64
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import scene as sc  # noqa: E402

try:
    import rhino3dm
except ImportError:
    sys.exit("error: rhino3dm is not installed in this Python interpreter")

RHINO_FILE_VERSION = 8
V8_API = rhino3dm.__version__.startswith("8.")
ABSOLUTE_TOLERANCE_MM = 0.01
LAYER_COLOR = (0, 0, 0, 255)
# Coordinates are stored as doubles, so they must survive the round trip
# far more precisely than the model tolerance.
CHECK_TOLERANCE_MM = 1e-6


def build_model(scene: sc.Scene) -> "rhino3dm.File3dm":
    model = rhino3dm.File3dm()
    model.Settings.ModelUnitSystem = rhino3dm.UnitSystem.Millimeters
    model.Settings.ModelAbsoluteTolerance = ABSOLUTE_TOLERANCE_MM
    for key, value in (("lidar_to_cad.review_id", scene.review_id), ("lidar_to_cad.schema", str(sc.SCHEMA_VERSION))):
        if V8_API:
            model.Strings[key] = value
        else:
            model.Strings.SetString(key, value)

    layer_index = {}
    for name in scene.layers:
        index = model.Layers.AddLayer(name, LAYER_COLOR)
        # rhino3dm renames clashing names instead of failing, so compare.
        if index < 0 or model.Layers[index].Name != name:
            raise sc.SceneError(f"Rhino rejected layer name {name!r}")
        layer_index[name] = index

    for box in scene.objects:
        bounds = rhino3dm.BoundingBox(rhino3dm.Point3d(*box.min), rhino3dm.Point3d(*box.max))
        brep = rhino3dm.Brep.CreateFromBox(rhino3dm.Box(bounds) if V8_API else bounds)
        if brep is None or not brep.IsSolid:
            raise sc.SceneError(f"could not build a closed solid for {box.id!r}")
        attributes = rhino3dm.ObjectAttributes()
        attributes.Name = box.id
        attributes.LayerIndex = layer_index[box.layer]
        for key, value in sc.provenance(scene, box).items():
            attributes.SetUserString(key, value)
        model.Objects.AddBrep(brep, attributes)
    return model


def check_model(path: str, scene: sc.Scene) -> None:
    """Reopen the written file and compare it with the scene."""
    model = rhino3dm.File3dm.Read(str(path))
    if model is None:
        raise sc.SceneError(f"cannot reopen {path}")
    problems = []
    if model.Settings.ModelUnitSystem != rhino3dm.UnitSystem.Millimeters:
        problems.append(f"model units are {model.Settings.ModelUnitSystem}, expected millimetres")
    key = "lidar_to_cad.review_id"
    if (model.Strings[key] if V8_API else model.Strings.GetValue(key)) != scene.review_id:
        problems.append("document review_id is missing or different")

    layers = {model.Layers[i].Index: model.Layers[i].Name for i in range(len(model.Layers))}
    if sorted(layers.values()) != sorted(scene.layers):
        problems.append(f"layers {sorted(layers.values())} != {sorted(scene.layers)}")

    found = {}
    for obj in model.Objects:
        name = obj.Attributes.Name
        if name in found:
            problems.append(f"object name {name!r} appears twice")
        found[name] = obj
    expected = {box.id: box for box in scene.objects}
    if set(found) != set(expected):
        problems.append(f"object names {sorted(found)} != {sorted(expected)}")

    for box_id in sorted(set(found) & set(expected)):
        obj, box = found[box_id], expected[box_id]
        geometry = obj.Geometry
        if not isinstance(geometry, rhino3dm.Brep):
            problems.append(f"{box_id}: geometry is {type(geometry).__name__}, expected Brep")
            continue
        if not (geometry.IsValid and geometry.IsSolid and len(geometry.Faces) == 6):
            problems.append(f"{box_id}: not a valid closed 6-face solid")
        bbox = geometry.GetBoundingBox() if V8_API else geometry.GetBoundingBox(True)
        actual = (bbox.Min.X, bbox.Min.Y, bbox.Min.Z, bbox.Max.X, bbox.Max.Y, bbox.Max.Z)
        if not all(
            sc.close_enough(a, e, CHECK_TOLERANCE_MM) for a, e in zip(actual, box.min + box.max)
        ):
            problems.append(f"{box_id}: bounds {actual} != {box.min + box.max}")
        if layers.get(obj.Attributes.LayerIndex) != box.layer:
            problems.append(f"{box_id}: on layer {layers.get(obj.Attributes.LayerIndex)!r}, expected {box.layer!r}")
        for key, value in sc.provenance(scene, box).items():
            if obj.Attributes.GetUserString(key) != value:
                problems.append(f"{box_id}: user text {key} is missing or different")
    if problems:
        raise sc.SceneError("saved model failed checks:\n  " + "\n  ".join(problems))


def export(scene_path: str, output_path: str) -> str:
    scene = sc.load_scene(scene_path)
    sc.check_new_output(output_path, ".3dm")  # fail fast, before any work
    model = build_model(scene)

    def write_and_check(tmp):
        # Writing to a filename records the absolute path in the archive.
        options = rhino3dm.File3dmWriteOptions()
        options.Version = RHINO_FILE_VERSION
        tmp.write_bytes(base64.b64decode(model.Encode(options), validate=True))
        check_model(str(tmp), scene)

    out = sc.publish_new_file(output_path, ".3dm", write_and_check)
    return (
        f"wrote {out}: {len(scene.objects)} solids on {len(scene.layers)} layers, "
        f"units mm, review_id {scene.review_id!r}, reopened and checked"
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("scene", help="reviewed scene JSON (schema 1, units mm)")
    parser.add_argument("output", help="new .3dm file to create (never overwritten)")
    args = parser.parse_args(argv)
    try:
        print(export(args.scene, args.output))
    except sc.SceneError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
