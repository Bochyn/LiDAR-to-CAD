"""Write a simple, local IFC4 coordination model and verify its actual geometry."""

import argparse
from pathlib import Path

import scene

try:
    import numpy as np
    import ifcopenshell as ifc
    import ifcopenshell.geom
    from ifcopenshell.api import aggregate, context, geometry, project, pset, root, spatial, unit
    from ifcopenshell.util import element, shape
    from ifcopenshell.util.unit import calculate_unit_scale
except ImportError as exc:
    raise SystemExit(
        "Install IfcOpenShell in the export environment. See references/export.md."
    ) from exc


def category(box):
    # A fitting can span multiple simple solids. Do not invent a parametric door or window.
    return {"Walls": "IfcWall", "Slabs": "IfcSlab"}.get(box.layer, "IfcBuildingElementProxy")


def write(model, path):
    f = project.create_file(version="IFC4")
    parent = root.create_entity(f, ifc_class="IfcProject", name="Room survey")
    unit.assign_unit(f, units=[unit.add_si_unit(f, unit_type="LENGTHUNIT", prefix="MILLI")])
    world = context.add_context(f, context_type="Model")
    body = context.add_context(
        f, context_type="Model", context_identifier="Body", target_view="MODEL_VIEW", parent=world
    )
    for cls, name in (
        ("IfcSite", "Local"),
        ("IfcBuilding", "Survey"),
        ("IfcBuildingStorey", "Level 1"),
    ):
        node = root.create_entity(f, ifc_class=cls, name=name)
        aggregate.assign_object(f, products=[node], relating_object=parent)
        parent = node
    for box in model.objects:
        obj = root.create_entity(f, ifc_class=category(box), name=box.id)
        spatial.assign_container(f, products=[obj], relating_structure=parent)
        x, y, z = (v / 1000 for v in box.size)
        solid = geometry.add_wall_representation(f, context=body, length=x, thickness=y, height=z)
        geometry.assign_representation(f, product=obj, representation=solid)
        mat = np.eye(4)
        mat[:3, 3] = np.asarray(box.min) / 1000
        geometry.edit_object_placement(f, product=obj, matrix=mat, is_si=True)
        properties = pset.add_pset(f, product=obj, name="LiDAR_to_CAD")
        pset.edit_pset(f, pset=properties, properties=scene.provenance(model, box))
    f.write(str(path))


def check(model, path):
    f = ifc.open(str(path))
    if f.schema != "IFC4" or calculate_unit_scale(f) != 0.001:
        raise ValueError("Expected IFC4 with millimetre project units")
    levels = f.by_type("IfcBuildingStorey")
    elements = f.by_type("IfcElement")
    by_name = {obj.Name: obj for obj in elements}
    if (
        len(levels) != 1
        or len(elements) != len(model.objects)
        or set(by_name) != {b.id for b in model.objects}
    ):
        raise ValueError("IFC storey or object mismatch")
    settings = ifcopenshell.geom.settings()
    settings.set("use-world-coords", True)
    for box in model.objects:
        obj = by_name[box.id]
        if obj.is_a() != category(box) or element.get_container(obj) != levels[0]:
            raise ValueError(f"{box.id}: wrong IFC class or storey")
        props = element.get_pset(obj, "LiDAR_to_CAD") or {}
        if any(props.get(k) != v for k, v in scene.provenance(model, box).items()):
            raise ValueError(f"{box.id}: property mismatch")
        placed = ifcopenshell.geom.create_shape(settings, obj)
        vertices = shape.get_vertices(placed.geometry) * 1000
        bounds = [vertices.min(axis=0), vertices.max(axis=0)]
        if not np.allclose(bounds, [box.min, box.max], rtol=0, atol=0.001):
            raise ValueError(f"{box.id}: IFC bounds mismatch")
        volume = shape.get_volume(placed.geometry) * 1e9
        if not np.isclose(volume, np.prod(box.size), rtol=1e-5, atol=0.001):
            raise ValueError(f"{box.id}: IFC volume mismatch")


def export(model, out):
    def save(path):
        write(model, path)
        check(model, path)

    return scene.publish_new_file(out, ".ifc", save)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("source", type=Path)
    cli.add_argument("out", type=Path)
    args = cli.parse_args()
    try:
        model = scene.load_scene(args.source)
        result = export(model, args.out)
    except (OSError, ValueError, RuntimeError) as exc:
        cli.error(str(exc))
    print(f"{result}: {len(model.objects)} IFC4 elements, millimetres. Reopened and checked.")
