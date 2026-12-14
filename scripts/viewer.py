"""Pack one reviewed survey into a private, standalone room.html."""
import argparse
import base64
import csv
import json
import random
import re
import struct
import tempfile
from pathlib import Path

import build
import cloud
import review
import scene

HERE = Path(__file__).resolve().parent


def text(s):
    if not isinstance(s, str) or not s.strip() or len(s) > 1000:
        raise ValueError("Expected 1–1,000 characters of text")
    return s.strip()


def photo(folder, name, budget):
    if not isinstance(name, str) or not re.fullmatch(r"[\w -][\w .-]*\.(?:jpg|jpeg|png)", name, re.I):
        raise ValueError("Use simple JPEG or PNG filenames inside CASE/photos")
    path = folder / name
    if folder.is_symlink() or path.is_symlink() or not path.is_file() or path.resolve().parent != folder.resolve():
        raise ValueError(f"Expected a local photo copy: {name}")
    if path.stat().st_size > min(5_000_000, budget):
        raise ValueError("Resize photo copies to ≤5 MB each, ≤60 MB combined")
    data = path.read_bytes()
    if data.startswith(b"\xff\xd8\xff") and data.endswith(b"\xff\xd9"):
        mime = "jpeg"
    elif data.startswith(b"\x89PNG\r\n\x1a\n") and data.endswith(b"IEND\xaeB\x60\x82"):
        mime = "png"
    else:
        raise ValueError(f"Invalid image signature: {name}")
    if b"Exif\0\0" in data or (mime == "png" and b"eXIf" in data):
        raise ValueError(f"Apply orientation and export a copy without EXIF first: {name}")
    return "data:image/" + mime + ";base64," + base64.b64encode(data).decode(), len(data)


def position(record, frame):
    if "at_mm" in record:
        if "offset_mm" in record or "height_mm" in record:
            raise ValueError("Choose either at_mm or wall measurements")
        return cloud.finite(record["at_mm"], 3)
    wall = record.get("wall")
    if not frame or not wall:
        raise ValueError("Use at_mm for a custom scene or specify a room wall")
    dx, dz = cloud.finite([record["offset_mm"], record["height_mm"]], 2)
    x, y, z, end_x, end_y, top = frame
    span = end_x-x if wall in ("north", "south") else end_y-y
    if not 0 <= dx <= span or not 0 <= dz <= top-z:
        raise ValueError(f"{record['id']}: measurement outside the inside faces")
    return {"north":[x+dx,end_y,z+dz], "south":[x+dx,y,z+dz],
            "west":[x,y+dx,z+dz], "east":[end_x,y+dx,z+dz]}[wall]


def inventory(case, doc, bounds, frame=None):
    """Only copy explicitly selected fields and referenced images into the page."""
    items, photos, parts, index, seen = [], [], [], {}, set()
    budget = 60_000_000
    if not isinstance(doc.get("items"), list) or not doc["items"]:
        raise ValueError("Add one or more details to details.json")
    for record in doc["items"]:
        if not isinstance(record, dict):
            raise ValueError("Each item must be an object")
        item = {key: text(record[key]) for key in ("id", "kind", "name", "note", "status")}
        key, status = item["id"], item["status"]
        if not re.fullmatch(r"[\w][\w.-]{0,30}", key) or key.casefold() in seen:
            raise ValueError(f"Expected a unique short detail ID: {key}")
        seen.add(key.casefold())
        if status not in (*scene.STATUSES, "unverified"):
            raise ValueError(f"{key}: unknown status")
        item["wall"] = record.get("wall")
        if item["wall"] not in (None, "south", "north", "west", "east"):
            raise ValueError(f"{key}: invalid wall")
        pos = item["at"] = position(record, frame)
        if any(not bounds[i]-100 <= v <= bounds[i+3]+100 for i, v in enumerate(pos)):
            raise ValueError(f"{key} lies outside the scene. Check units, origin and axes.")
        sizes = record.get("dimensions_mm", {})
        if not isinstance(sizes, dict):
            raise ValueError(f"{key}: dimensions_mm must map names to millimetres")
        item["dims"] = [[text(k), cloud.finite([v], 1)[0]] for k, v in sizes.items()]
        item["photos"] = []
        for shot in record.get("photos", []):
            if not isinstance(shot, dict):
                raise ValueError("Each photo needs a file field")
            name = text(shot["file"])
            if name not in index:
                uri, size = photo(case / "photos", name, budget)
                budget -= size
                index[name] = len(photos)
                photos.append(uri)
            p = shot.get("point")
            if p is not None and not all(0 <= v <= 1 for v in cloud.finite(p, 2)):
                raise ValueError(f"{key}: photo point must be in [0,1] from top left")
            item["photos"].append([index[name], p])
        item["parts"] = []
        for j, b in enumerate(record.get("parts", []), 1):
            cloud.finite(b, 6)
            if status == "unverified" or any(b[k] >= b[k+3] for k in range(3)):
                raise ValueError(f"{key}: only model located parts with positive sizes")
            if any(not bounds[k%3]-100 <= v <= bounds[k%3+3]+100 for k,v in enumerate(b)):
                raise ValueError(f"{key}: part outside the scene")
            name = f"{key}-{j}"
            item["parts"].append(name)
            parts.append(dict(id=name, layer="Details", min=b[:3], max=b[3:],
                              status=status, evidence=item["note"]))
        items.append(item)
    return items, photos, parts


def samples(path, config, bounds, limit=120000):
    """Seeded reservoir sampling bounds the embedded scan size. Never snap to walls."""
    rng = random.Random(37)
    selected, inside, total = [], 0, 0
    colored = False
    for p in cloud.points(path, config, color=True):
        total += 1
        if not all(bounds[k]-50 <= p[k] <= bounds[k+3]+50 for k in range(3)):
            continue
        inside += 1
        j = inside-1 if inside <= limit else rng.randrange(inside)
        if j >= limit:
            continue
        rgb = p[3:] or (117, 147, 205)
        if not all(0 <= v <= 255 and int(v) == v for v in rgb):
            raise ValueError("Expected byte RGB channels")
        colored = len(p) == 6
        packed = struct.pack("<3f3B", *p[:3], *map(int, rgb))
        if j == len(selected):
            selected.append(packed)
        else:
            selected[j] = packed
    if len(selected) < 3:
        raise ValueError("No usable points inside the model. Check survey and scene coordinates.")
    return dict(total=total, count=len(selected), colored=colored,
                cloud=base64.b64encode(b"".join(selected)).decode())


def compose(case, document, shell, config, scan, frame=None):
    """The viewer uses the CAD coordinate system in local Z-up millimetres."""
    model = scene.validate_scene(shell)
    bounds = ([min(b.min[i] for b in model.objects) for i in range(3)] +
              [max(b.max[i] for b in model.objects) for i in range(3)])
    items, photos, parts = inventory(case, document, bounds, frame)
    enriched = {**shell, "objects": shell["objects"] + parts}
    boxes = [[b.id, b.layer, *b.min, *b.max] for b in scene.validate_scene(enriched).objects]
    payload = dict(title=text(document["title"]), synthetic=document.get("synthetic") is True,
                   boxes=boxes, bounds=bounds, frame=frame or bounds,
                   items=items, photos=photos, **samples(scan, config, bounds))
    return payload, enriched


def render(payload):
    data = json.dumps(payload, allow_nan=False, ensure_ascii=True, separators=(",", ":"))
    template = (HERE / "viewer.html").read_text(encoding="utf-8")
    return template.replace("__ROOM_DATA__", data.replace("<", r"\u003c"))


def pack(case, data, shell):
    room = data["config"].get("room")
    frame = None
    if room:
        frame = [data["sections"][room[axis]][end] for end in ("low_mm", "high_mm") for axis in "xyz"]
    doc = scene.read_record(case / "details.json")
    return compose(case, doc, shell, data["config"], review.inputs(case)[1], frame)


def demo_html():
    # Fixed fictional inputs. No receipt is created or accepted by this shortcut.
    with tempfile.TemporaryDirectory() as root:
        case = Path(root) / "room"
        review.demo(case)
        data = review.inspect(case)
        payload, _ = pack(case, data, build.room_scene(data))
        return render(payload)


def save(path, html):
    scene.publish_new_file(path, ".html", lambda tmp: tmp.write_text(html, encoding="utf-8"))


def create(case, out, model=None, scene_out=None):
    model = model or case / "model"
    receipt = scene.read_record(model / "verified.json")
    data = review.inspect(case)
    if receipt.get("review_id") != data["review_id"]:
        raise ValueError("The scan or survey changed. Repeat the review.")
    build.verify(data, receipt["decision"])
    shell = scene.read_record(model / "scene.json")
    if shell.get("review_id") != data["review_id"]:
        raise ValueError("Use the model from the same review")
    payload, enriched = pack(case, data, shell)
    if review.fingerprint(review.inputs(case)) != data["review_id"]:
        raise ValueError("Inputs changed during packing. Repeat the review.")
    scene.check_new_output(out, ".html")
    if scene_out:
        scene.publish_new_file(scene_out, ".json", lambda tmp: tmp.write_text(
            json.dumps(enriched, indent=2, allow_nan=False) + "\n", encoding="utf-8"))
    save(out, render(payload))
    print(f'{len(payload["items"])} items, {len(payload["photos"])} images, '
          f'{payload["count"]:,} of {payload["total"]:,} points. Keep this page private.')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--demo", action="store_true", help="Use only the bundled fictional example")
    source.add_argument("case", nargs="?", type=Path)
    parser.add_argument("--out", type=Path, help="New HTML path, default CASE/room.html or ./room.html")
    parser.add_argument("--model", type=Path, help="Folder from build.py, default CASE/model")
    parser.add_argument("--scene-out", type=Path, help="Optional new JSON scene with detail solids for CAD")
    args = parser.parse_args()
    out = args.out or (args.case or Path.cwd()) / "room.html"
    try:
        if args.demo:
            if args.model or args.scene_out:
                parser.error("--demo only accepts --out")
            save(out, demo_html())
        else:
            create(args.case, out, args.model, args.scene_out)
    except (OSError, ValueError, TypeError, IndexError, KeyError, OverflowError, csv.Error, struct.error) as exc:
        parser.error(str(exc))
    print("Open", out.resolve().as_uri())


if __name__ == "__main__":
    main()
