"""Verify the reviewer’s download against current inputs and optionally build a room."""
import argparse
import csv
import json
import math
from pathlib import Path

from check_scale import positive
from cloud import finite
from review import inspect, validate_anchors
from scene import read_record, validate_scene


def alignment(anchors, threshold):
    """Least squares similarity from image (y down) to scan (y up), without shear."""
    fit, check = [], []
    validate_anchors(anchors)
    for a in anchors:
        label, role = a["id"], a["role"]
        u, v = a["plan_px"]
        x, y = a["scan_mm"]
        (fit if role == "fit" else check).append((u, -v, x, y, label))
    if len(fit) < 2 or not check:
        raise ValueError("Use two fit anchors and a separate check")
    u0, v0, x0, y0 = (sum(col)/len(fit) for col in list(zip(*fit))[:4])
    denom = sum((u-u0)**2 + (v-v0)**2 for u, v, *_ in fit)
    if denom <= 0:
        raise ValueError("Coincident fit anchors")
    a = sum((u-u0)*(x-x0)+(v-v0)*(y-y0) for u, v, x, y, _ in fit)/denom
    b = sum((u-u0)*(y-y0)-(v-v0)*(x-x0) for u, v, x, y, _ in fit)/denom
    scale = positive(math.hypot(a, b), "plan scale")
    dx, dy = x0-a*u0+b*v0, y0-b*u0-a*v0
    errors = {k: math.hypot(a*u-b*v+dx-x, b*u+a*v+dy-y) for u, v, x, y, k in fit + check}
    if not all(math.isfinite(x) for x in errors.values()):
        raise ValueError("Invalid residuals")
    # A third point on the baseline cannot disambiguate a mirrored plan.
    p, q = fit[0], max(fit, key=lambda x: math.dist(x[:2], fit[0][:2]))

    def side(r, i):
        return (q[i]-p[i])*(r[i+1]-p[i+1]) - (q[i+1]-p[i+1])*(r[i]-p[i])

    if not any(side(r, 0)*side(r, 2) > 0 for r in check):
        raise ValueError("Add an off-axis check on the matching side of the fit baseline")
    if threshold and max(errors.values()) > float(threshold):
        raise ValueError("Anchor outside max_error_mm. Correct the overlay and review again.")
    return {"plan_px_to_scan_mm": [[a, b, dx], [b, -a, dy]], "mm_per_pixel": scale, "errors_mm": errors}


def verify(data, decision):
    if decision.get("review_id") != data["review_id"]:
        raise ValueError("Review does not match these inputs. Regenerate and review again.")
    if decision.get("decision") != "approved" or decision.get("confirmed") is not True:
        raise ValueError("Human confirmation required. Address the reviewer’s notes first.")
    if decision.get("mode") != ("overlay" if data["plan"] else "scan-only"):
        raise ValueError("Review mode does not match inputs")
    result = {"review_id": data["review_id"], "decision": decision, "scale_applied": 1,
              "scale": data["scale"], "sections": data["sections"]}
    if data["plan"]:
        result["alignment"] = alignment(decision["anchors"], data["config"].get("max_error_mm"))
    if "room_checks" in data:
        result["room_checks"] = data["room_checks"]
    return result


def room_scene(data):
    """One orthogonal room. Use observed interior faces and explicit construction assumptions."""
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


def build(case, receipt, out):
    decision = read_record(receipt)
    data = inspect(case)
    verified = verify(data, decision)
    files = {"verified.json": verified}
    if "room" in data["config"]:
        files["scene.json"] = room_scene(data)
    encoded = {name: json.dumps(obj, indent=2, allow_nan=False) for name, obj in files.items()}
    out.mkdir(parents=True, exist_ok=False)
    for name, content in encoded.items():
        (out / name).write_text(content + "\n", encoding="utf-8")
        print(out / name)
    if "room" not in data["config"]:
        print("Alignment reviewed. No room recipe. Follow SKILL.md for project-specific modeling.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("case", type=Path)
    parser.add_argument("approval", type=Path, help="Reviewer’s decision JSON")
    parser.add_argument("--out", type=Path, help="New directory, default CASE/model")
    args = parser.parse_args()
    try:
        build(args.case, args.approval, args.out or args.case / "model")
    except (OSError, ValueError, TypeError, IndexError, KeyError, OverflowError, csv.Error) as exc:
        parser.error(str(exc))
