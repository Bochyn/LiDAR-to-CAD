"""Build the same checked rectangular shell during review and export."""
from check_scale import positive
from cloud import finite
from scene import validate_scene


def room_scene(data):
    """Check an agent-traced orthogonal layout or construct a rectangular room."""
    if "layout" in data["config"]:
        if "room" in data["config"]:
            raise ValueError("Choose room or layout, never both")
        scene = {"schema": 1, "units": "mm", "review_id": data["review_id"],
                 "objects": data["config"]["layout"]}
        boxes = validate_scene(scene).objects
        mid = sum(data["config"]["slice_mm"]) / 2
        if not any(b.layer == "Walls" and b.min[2] <= mid < b.max[2] for b in boxes):
            raise ValueError("The chosen section must cut the proposed Walls")
        for i, b in enumerate(boxes):
            if b.layer not in ("Walls", "Slabs"):
                raise ValueError("Use Walls and Slabs in layout. Add fixtures to details.json.")
            for other in boxes[:i]:
                if all(min(b.max[k], other.max[k]) - max(b.min[k], other.min[k]) > 1e-6 for k in range(3)):
                    raise ValueError(f"Overlapping layout parts: {b.id} and {other.id}")
        return scene
    spec = data["config"]["room"]
    sections = data["sections"]
    floor, walls = positive(spec["slab_mm"], "slab_mm"), positive(spec["wall_mm"], "wall_mm")
    objects = []

    def bounds(axis):
        pair = sections[spec[axis]]
        return pair["low_mm"], pair["high_mm"]

    def box(name, layer, lower, upper, status, evidence):
        objects.append({"id": name, "layer": layer, "min": lower, "max": upper,
                        "status": status, "evidence": evidence})

    x0, x1 = bounds("x")
    y0, y1 = bounds("y")
    z0, z1 = bounds("z")
    origin = "Inside faces from " + ", ".join(spec[k] for k in "xyz")
    box("Floor", "Slabs", [x0, y0, z0-floor], [x1, y1, z0], "assumed",
        f"{origin}. Slab depth assumed {floor:g} mm.")
    sides = {"south": (y0-walls, y0), "north": (y1, y1+walls),
             "west": (x0-walls, x0), "east": (x1, x1+walls)}
    openings = spec.get("openings", [])
    if any(o["wall"] not in sides for o in openings):
        raise ValueError("Unknown wall. Use south, north, west or east.")
    if len({o["id"] for o in openings}) != len(openings):
        raise ValueError("Duplicate opening ID")
    for wall, (near, far) in sides.items():
        along_x = wall in ("south", "north")
        start, end = (x0, x1) if along_x else (y0, y1)
        # North and south own the corners. End panels must not overlap.
        cursor = start-walls if along_x else start
        note = f"{origin}. Wall depth assumed {walls:g} mm."

        def panel(lo, hi, bottom, top, label, evidence):
            if hi == lo or top == bottom:
                return
            lower = [lo, near, bottom] if along_x else [near, lo, bottom]
            upper = [hi, far, top] if along_x else [far, hi, top]
            box(f"{wall}-{label}", "Walls", lower, upper, "inferred", evidence)

        for o in sorted((o for o in openings if o["wall"] == wall), key=lambda o: o["at_mm"]):
            offset, width, sill, head = finite([o[k] for k in ("at_mm", "width_mm", "bottom_mm", "top_mm")], 4)
            lo, hi = start+offset, start+offset+width
            if not (start <= lo < hi <= end and lo >= cursor and 0 <= sill < head <= z1-z0):
                raise ValueError(f"{o['id']}: overlapping or out-of-wall opening")
            label = o["id"]
            if not isinstance(o.get("evidence"), str) or not o["evidence"].strip():
                raise ValueError(f"{label} needs an evidence note")
            info = note + " " + o["evidence"]
            panel(cursor, lo, z0, z1, label+"-before", info)
            panel(lo, hi, z0, z0+sill, label+"-below", info)
            panel(lo, hi, z0+head, z1, label+"-above", info)
            cursor = hi
        panel(cursor, end+walls if along_x else end, z0, z1, "end", note)
    scene = {"schema": 1, "units": "mm", "review_id": data["review_id"], "objects": objects}
    validate_scene(scene)
    return scene
