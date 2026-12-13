"""Export a reviewed scene JSON to a Blender .blend file of separate solids.

Usage (tested with Blender 5.3.1):
    blender --background --factory-startup --disable-autoexec \
        --python-exit-code 1 --python scripts/export_blender.py -- SCENE.json OUTPUT.blend

The scene is in millimetres; Blender coordinates are metres (1 unit = 1 m,
lengths displayed in mm). Every scene object becomes one closed 8-vertex box
mesh object with its origin at the box centre, linked to a collection named
after its "layer", named by its ID and carrying provenance as custom
properties. The file is reopened and checked before OUTPUT.blend is created;
an existing OUTPUT.blend is never overwritten.
"""

from __future__ import annotations

import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import scene as sc  # noqa: E402

try:
    import bpy
except ImportError:
    sys.exit("error: run this script with Blender (see --help in the file header)")

MM_TO_M = 0.001
# The required flags keep user preferences, add-ons, startup files and
# scripts embedded in .blend files out of the export.
REQUIRED_FLAGS = {  # flag: accepted spellings
    "--background": ("--background", "-b"),
    "--factory-startup": ("--factory-startup",),
    "--disable-autoexec": ("--disable-autoexec", "-Y"),
}

# Blender stores coordinates as 32-bit floats, so the round trip is exact only
# to about 1e-7 of the coordinate's magnitude.
def tolerance_m(value_m: float) -> float:
    return 1e-6 * max(1.0, abs(value_m))


BOX_FACES = (  # outward-facing quads over the corner order used below
    (0, 3, 2, 1), (4, 5, 6, 7),  # bottom (-z), top (+z)
    (0, 1, 5, 4), (2, 3, 7, 6),  # front (-y), back (+y)
    (1, 2, 6, 5), (3, 0, 4, 7),  # right (+x), left (-x)
)


def check_isolation() -> None:
    blender_args = sys.argv[: sys.argv.index("--")] if "--" in sys.argv else sys.argv
    missing = [flag for flag, spellings in REQUIRED_FLAGS.items()
               if not any(s in blender_args for s in spellings)]
    if missing or not bpy.app.background:
        raise sc.SceneError(f"run Blender with {' '.join(REQUIRED_FLAGS)} (missing: {' '.join(missing)})")


def reset_to_empty_file() -> None:
    bpy.ops.wm.read_homefile(use_empty=True, use_factory_startup=True)
    for collection in (bpy.data.objects, bpy.data.meshes, bpy.data.collections):
        for item in list(collection):
            collection.remove(item)


def build_file(scene: sc.Scene) -> None:
    reset_to_empty_file()
    blend_scene = bpy.context.scene
    units = blend_scene.unit_settings
    units.system = "METRIC"
    units.scale_length = 1.0
    units.length_unit = "MILLIMETERS"
    blend_scene["lidar_to_cad.review_id"] = scene.review_id
    blend_scene["lidar_to_cad.schema"] = str(sc.SCHEMA_VERSION)

    collections = {}
    for name in scene.layers:
        collection = bpy.data.collections.new(name)
        blend_scene.collection.children.link(collection)
        collections[name] = collection

    for box in scene.objects:
        hx, hy, hz = (s * MM_TO_M / 2.0 for s in box.size)
        corners = [(-hx, -hy, -hz), (hx, -hy, -hz), (hx, hy, -hz), (-hx, hy, -hz),
                   (-hx, -hy, hz), (hx, -hy, hz), (hx, hy, hz), (-hx, hy, hz)]
        mesh = bpy.data.meshes.new(box.id)
        mesh.from_pydata(corners, [], BOX_FACES)
        mesh.validate()
        obj = bpy.data.objects.new(box.id, mesh)
        obj.location = tuple(c * MM_TO_M for c in box.center)
        for key, value in sc.provenance(scene, box).items():
            obj[key] = value
        collections[box.layer].objects.link(obj)
        if obj.name != box.id or collections[box.layer].name != box.layer:
            raise sc.SceneError(f"Blender renamed {box.id!r} or its collection")
    bpy.context.view_layer.update()


def check_file(scene: sc.Scene) -> None:
    """Compare the currently open (reopened) file with the scene."""
    problems = []
    blend_scene = bpy.context.scene
    units = blend_scene.unit_settings
    if (units.system, units.scale_length) != ("METRIC", 1.0):
        problems.append(f"units {units.system} x{units.scale_length}, expected METRIC x1.0")
    if units.length_unit != "MILLIMETERS":
        problems.append("expected dimensions displayed in mm")
    if blend_scene.get("lidar_to_cad.review_id") != scene.review_id:
        problems.append("scene review_id is missing or different")

    top = {c.name for c in blend_scene.collection.children}
    if top != set(scene.layers):
        problems.append(f"collections {sorted(top)} != {sorted(scene.layers)}")

    expected = {box.id: box for box in scene.objects}
    found = {obj.name: obj for obj in bpy.data.objects}
    if set(found) != set(expected):
        problems.append(f"objects {sorted(found)} != {sorted(expected)}")

    for box_id in sorted(set(found) & set(expected)):
        obj, box = found[box_id], expected[box_id]
        if obj.type != "MESH":
            problems.append(f"{box_id}: type {obj.type}, expected MESH")
            continue
        mesh = obj.data
        if mesh.users != 1:
            problems.append(f"{box_id}: mesh data is shared, so the part is not independently editable")
        if not is_closed_box(mesh):
            problems.append(f"{box_id}: mesh is not a closed 8-vertex, 6-face box")
        world = [obj.matrix_world @ v.co for v in mesh.vertices]
        actual = [min(p[i] for p in world) for i in range(3)] + [max(p[i] for p in world) for i in range(3)]
        wanted = [c * MM_TO_M for c in box.min + box.max]
        if not all(sc.close_enough(a, e, tolerance_m(e)) for a, e in zip(actual, wanted)):
            problems.append(f"{box_id}: bounds (m) {tuple(actual)} != {tuple(wanted)}")
        owners = [c.name for c in obj.users_collection]
        if owners != [box.layer]:
            problems.append(f"{box_id}: in collections {owners}, expected [{box.layer!r}]")
        for key, value in sc.provenance(scene, box).items():
            if obj.get(key) != value:
                problems.append(f"{box_id}: property {key} is missing or different")
    if problems:
        raise sc.SceneError("saved file failed checks:\n  " + "\n  ".join(problems))


def is_closed_box(mesh) -> bool:
    if (len(mesh.vertices), len(mesh.polygons), len(mesh.edges)) != (8, 6, 12):
        return False
    edge_faces = {}
    for polygon in mesh.polygons:
        for edge in polygon.edge_keys:
            edge_faces[edge] = edge_faces.get(edge, 0) + 1
    if len(edge_faces) != 12 or any(n != 2 for n in edge_faces.values()):
        return False
    # Outward normals: each face normal points away from the box centre.
    return all(p.normal.dot(p.center) > 0 for p in mesh.polygons)


def export(scene_path: str, output_path: str) -> str:
    check_isolation()
    scene = sc.load_scene(scene_path)
    sc.check_new_output(output_path, ".blend")  # fail fast, before any work
    build_file(scene)

    def write_and_check(tmp):
        # Factory workspaces can point the file browser at the user's home.
        # Save a normal project, with relative paths and a view framing this room.
        low = [min(box.min[i] for box in scene.objects) for i in range(3)]
        high = [max(box.max[i] for box in scene.objects) for i in range(3)]
        center = [(l+h)*0.5*MM_TO_M for l, h in zip(low, high)]
        span = max(h-l for l, h in zip(low, high)) * MM_TO_M
        for screen in bpy.data.screens:
            for area in screen.areas:
                for space in area.spaces:
                    if space.type == "FILE_BROWSER" and space.params:
                        # A shorter value alone leaves the old bytes after the NUL.
                        space.params.directory = b"_" * len(space.params.directory)
                        space.params.directory = b"//"
                    if space.type == "VIEW_3D" and space.region_3d:
                        space.region_3d.view_location = center
                        space.region_3d.view_distance = span * 1.65
                        space.region_3d.view_perspective = "ORTHO"
        bpy.ops.wm.save_as_mainfile(filepath=str(tmp), compress=False, copy=True,
                                    relative_remap=False, check_existing=False)
        bpy.ops.wm.open_mainfile(filepath=str(tmp), load_ui=False, use_scripts=False)
        check_file(scene)

    out = sc.publish_new_file(output_path, ".blend", write_and_check)
    return (
        f"wrote {out}: {len(scene.objects)} solids in {len(scene.layers)} collections, "
        f"coordinates in m, review_id {scene.review_id!r}, reopened and checked"
    )


def main() -> int:
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    parser = argparse.ArgumentParser(
        prog="blender ... --python scripts/export_blender.py --",
        description=__doc__.splitlines()[0],
    )
    parser.add_argument("scene", help="reviewed scene JSON (schema 1, units mm)")
    parser.add_argument("output", help="new .blend file to create (never overwritten)")
    args = parser.parse_args(argv)
    try:
        print(export(args.scene, args.output))
    except sc.SceneError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
