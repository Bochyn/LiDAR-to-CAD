"""Pack one reviewed survey into a private, standalone room.html."""
import argparse
import base64
import csv
import importlib.util
import json
import random
import re
import struct
import tempfile
from pathlib import Path

import build
import cloud
import review
import quality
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
    mime = review.image_type(data, name)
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


def wall_detail(record, frame, openings):
    """Reuse the reviewed aperture or measured offsets for both the marker and CAD."""
    if not any(k in record for k in ("size_mm", "opening_id", "frame_mm")):
        return record
    if frame is None or any(k in record for k in ("parts", "at_mm")):
        raise ValueError("Wall presets require a room and no custom position or parts")
    result = dict(record)
    if "opening_id" in record:
        if any(k in record for k in ("wall", "offset_mm", "height_mm", "size_mm")):
            raise ValueError("The opening already determines the wall and position")
        gap = next((o for o in openings if o["id"] == record["opening_id"]), None)
        if gap is None:
            raise ValueError("Unknown opening_id. Check the reviewed survey.")
        width = gap["width_mm"]
        height = gap["top_mm"] - gap["bottom_mm"]
        result.update(
            wall=gap["wall"],
            offset_mm=gap["at_mm"] + width / 2,
            height_mm=gap["bottom_mm"] + height / 2,
        )
        if "frame_mm" not in record:
            return result
        trim, depth = cloud.finite(record["frame_mm"], 2)
        if not 0 < 2 * trim < min(width, height):
            raise ValueError("Frame must fit inside the opening")
    else:
        if "frame_mm" in record:
            raise ValueError("frame_mm requires opening_id")
        width, height, depth = cloud.finite(record["size_mm"], 3)
    wall = result.get("wall")
    if wall not in ("north", "south", "west", "east") or min(width, height, depth) <= 0:
        raise ValueError("Supply a room wall and positive detail dimensions")
    along = 0 if wall in ("north", "south") else 1
    normal = 1 - along
    cx = result["offset_mm"]
    cz = result["height_mm"]
    u, v = cx - width / 2, cx + width / 2
    z, t = cz - height / 2, cz + height / 2
    if (
        u < -0.001
        or z < -0.001
        or v > frame[along + 3] - frame[along] + 0.001
        or t > frame[5] - frame[2] + 0.001
    ):
        raise ValueError("Detail extends outside its wall")
    start = frame[normal] if wall in ("south", "west") else frame[normal + 3] - depth
    if start < frame[normal] or start + depth > frame[normal + 3] + 0.001:
        raise ValueError("Detail deeper than room")

    def part(a, b, low, high):
        left, right = frame[along] + a, frame[along] + b
        top, bottom = frame[2] + high, frame[2] + low
        if along == 0:
            return [left, start, bottom, right, start + depth, top]
        return [start, left, bottom, start + depth, right, top]

    if "opening_id" in record:
        result["parts"] = [
            part(u, u + trim, z, t),
            part(v - trim, v, z, t),
            part(u + trim, v - trim, t - trim, t),
        ]
        if gap["bottom_mm"] > 0:
            result["parts"].append(part(u + trim, v - trim, z, z + trim))
    else:
        result["parts"] = [part(u, v, z, t)]
    return result


def inventory(case, doc, bounds, frame=None, openings=()):
    """Only copy explicitly selected fields and referenced images into the page."""
    items, photos, parts, index, seen = [], [], [], {}, set()
    budget = 60_000_000
    if not isinstance(doc.get("items"), list):
        raise ValueError("Use an items list in details.json")
    for record in doc["items"]:
        if not isinstance(record, dict):
            raise ValueError("Each item must be an object")
        record = wall_detail(record, frame, openings)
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
        unplaced = status == "unverified" and not any(
            k in record for k in ("at_mm", "height_mm", "offset_mm", "parts")
        )
        pos = item["at"] = None if unplaced else position(record, frame)
        if pos and any(not bounds[i]-100 <= v <= bounds[i+3]+100 for i, v in enumerate(pos)):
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


def encode_point(p):
    rgb = p[3:] or (117, 147, 205)
    if not all(0 <= v <= 255 and int(v) == v for v in rgb):
        raise ValueError("Expected byte RGB channels")
    return struct.pack("<3f3B", *p[:3], *map(int, rgb))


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
        colored = len(p) == 6
        packed = encode_point(p)
        if j == len(selected):
            selected.append(packed)
        else:
            selected[j] = packed
    if len(selected) < 3:
        raise ValueError("No usable points inside the model. Check survey and scene coordinates.")
    return dict(total=total, count=len(selected), colored=colored,
                cloud=base64.b64encode(b"".join(selected)).decode())


def compose(case, document, shell, config, scan, frame=None, volume=None):
    """The viewer uses the CAD coordinate system in local Z-up millimetres."""
    model = scene.validate_scene(shell)
    bounds = ([min(b.min[i] for b in model.objects) for i in range(3)] +
              [max(b.max[i] for b in model.objects) for i in range(3)])
    items, photos, parts = inventory(case, document, bounds, frame, config.get("room",{}).get("openings",[]))
    enriched = {**shell, "objects": shell["objects"] + parts}
    boxes = [[b.id, b.layer, *b.min, *b.max] for b in scene.validate_scene(enriched).objects]
    if not frame:
        # A custom layout may have much thicker walls than the default recipe.
        # Cut at the inside face of each outer wall. Use a slab top as the floor.
        frame = list(bounds)
        slabs = [b.max[2] for b in model.objects if b.layer == "Slabs"]
        if slabs and max(slabs) < frame[5]:
            frame[2] = max(slabs)
        for k in (0, 1):
            walls = [b for b in model.objects if b.layer == "Walls" and b.size[k] < b.size[1-k]]
            low = [b.max[k] for b in walls if b.min[k] == bounds[k]]
            high = [b.min[k] for b in walls if b.max[k] == bounds[k+3]]
            left, right = min(low, default=bounds[k]), max(high, default=bounds[k+3])
            if left < right:
                frame[k], frame[k+3] = left, right
    payload = dict(title=text(document["title"]), synthetic=document.get("synthetic") is True,
                   boxes=boxes, bounds=bounds, frame=frame,
                   items=items, photos=photos, **(volume or samples(scan, config, bounds)))
    requested = config.get("requested", [])
    pending = []
    for group in quality.detail_counts(requested, document):
        k, n = group["kind"], group["unresolved"]
        if n and k in document.get("unresolved", {}):
            pending.append(f"{k} ({n} unresolved)")
        elif n or not group["records"]:
            pending.append(k)
    payload["pending"] = pending
    payload["unscaled"] = True
    return payload, enriched


def dimensions(interior):
    """Use clear faces in mm. Never round a length before multiplying."""
    x, y, z, u, v, h = interior
    width, depth, height = (u-x)/1000, (v-y)/1000, (h-z)/1000
    return dict(width=width, depth=depth, height=height,
                area=width*depth, volume=width*depth*height)


def portable_model(boxes):
    """GLB snapshot of the displayed solids. No names, images or private survey notes."""
    # One shared unit cube. The nodes convert Z-up millimetres to Y-up metres.
    vertices = [0.5 if i & bit else -0.5 for i in range(8) for bit in (1, 2, 4)]
    indices = bytes([0,2,1, 1,2,3, 4,5,6, 5,7,6, 0,1,4, 1,5,4,
                     2,6,3, 3,6,7, 0,4,2, 2,4,6, 1,3,5, 3,7,5])
    buf = struct.pack("<24f", *vertices) + indices
    palette = {"Walls": [.79, .84, .91, 1], "Slabs": [.50, .58, .69, 1],
               "Detail": [.12, .26, .63, 1]}
    nodes, meshes, materials, layers = [], [], [], []
    for _, layer, x, y, z, u, v, w in boxes:
        kind = layer if layer in palette else "Detail"
        if kind not in layers:
            layers.append(kind)
            materials.append(dict(pbrMetallicRoughness=dict(baseColorFactor=palette[kind], metallicFactor=0)))
            meshes.append(dict(primitives=[dict(attributes={"POSITION": 0}, indices=1, material=len(meshes))]))
        nodes.append(dict(mesh=layers.index(kind), translation=[(x+u)/2000, (z+w)/2000, -(y+v)/2000],
                          scale=[(u-x)/1000, (w-z)/1000, (v-y)/1000]))
    gltf = dict(asset={"version": "2.0"}, scene=0, scenes=[dict(nodes=list(range(len(nodes))))],
                nodes=nodes, materials=materials, meshes=meshes, buffers=[dict(byteLength=len(buf))],
                bufferViews=[dict(buffer=0, byteLength=96, target=34962),
                             dict(buffer=0, byteOffset=96, byteLength=len(indices), target=34963)],
                accessors=[dict(bufferView=0, componentType=5126, count=8, type="VEC3",
                                min=[-0.5]*3, max=[0.5]*3),
                           dict(bufferView=1, componentType=5121, count=len(indices), type="SCALAR")])
    body = json.dumps(gltf, allow_nan=False, separators=(",", ":")).encode()
    body += b" " * (-len(body) % 4)
    header = struct.pack("<4sIII4s", b"glTF", 2, 28+len(body)+len(buf), len(body), b"JSON")
    return base64.b64encode(header + body + struct.pack("<I4s", len(buf), b"BIN\0") + buf).decode()


def spaces(config, bounds):
    """Named camera targets in one shared frame. They never add or move geometry."""
    zones = config.get("spaces", [])
    if not isinstance(zones, list):
        raise ValueError("Use a list of spaces")
    result, names, interiors = [], set(), []
    for zone in zones:
        if not isinstance(zone, dict):
            raise ValueError("Use a name and a rect_mm for each space")
        name = text(zone["name"])
        x0, y0, x1, y1 = cloud.finite(zone["rect_mm"], 4)
        if (len(name) > 60 or name.casefold() in names or
                not (bounds[0]-100 <= x0 < x1 <= bounds[3]+100 and
                     bounds[1]-100 <= y0 < y1 <= bounds[4]+100)):
            raise ValueError("Give each space a unique short name and a rectangle inside the scan")
        names.add(name.casefold())
        target = dict(name=name, rect_mm=[x0, y0, x1, y1])
        # Ordinary rectangles only move the camera. Explicit floor and ceiling faces
        # opt a traced rectangular room into the area and volume calculations.
        if "clear_z_mm" in zone:
            z0, z1 = cloud.finite(zone["clear_z_mm"], 2)
            inside = [x0, y0, z0, x1, y1, z1]
            if ("layout" not in config or not z0 < z1 or
                    any(inside[k] < bounds[k] or inside[k+3] > bounds[k+3] for k in range(3))):
                raise ValueError("Keep clear room faces inside the traced layout")
            for part in config["layout"]:
                if all(min(inside[k+3], part["max"][k]) - max(inside[k], part["min"][k]) > 1e-6
                       for k in range(3)):
                    raise ValueError("Clear room faces intersect a wall or slab")
            if any(min(u, x1) > max(x, x0) and min(v, y1) > max(y, y0)
                   for x, y, u, v in interiors):
                raise ValueError("Clear room rectangles must not overlap")
            interiors.append(target["rect_mm"])
            target["dimensions"] = dimensions(inside)
        result.append(target)
    return result


def render(payload):
    data = json.dumps(payload, allow_nan=False, ensure_ascii=True, separators=(",", ":"))
    template = (HERE / "viewer.html").read_text(encoding="utf-8")
    if payload.get("preview"):
        # Share the final viewer, isolating its styles and IDs within one scrollable document.
        css = template.split("<style>", 1)[1].split("</style>", 1)[0]
        css = css.replace(":root", ".viewer").replace("body{", ".viewer{")
        css = css.replace("body.review", ".viewer.review").replace("60vh", "605px")
        body, script = template.split("<body>", 1)[1].split("<script>", 1)
        template = ('<template id="room-template"><style>' + css + '</style><div class="viewer">'
                    + body + '</div></template><script>(()=>{' + script.split("</script>", 1)[0]
                    + '})();</script>')
    template = template.replace("__LOGO__", review.logo_uri())
    return template.replace("__ROOM_DATA__", data.replace("<", r"\u003c"))


def pack(case, data, shell, volume=None):
    room = data["config"].get("room")
    frame = None
    if room:
        frame = [data["sections"][room[axis]][end] for end in ("low_mm", "high_mm") for axis in "xyz"]
    doc = scene.read_record(case / "details.json") if (case / "details.json").exists() else {}
    if volume:
        doc = {"title": "Room preview", "items": [], **doc}
    payload, solids = compose(case, doc, shell, data["config"], review.inputs(case)[1], frame, volume)
    payload["glb"] = portable_model(payload["boxes"])
    payload["spaces"] = zones = spaces(data["config"], payload["bounds"])
    if frame:
        payload["dimensions"] = dimensions(frame)
    elif zones and all("dimensions" in zone for zone in zones):
        # Overall spans can include partitions. Sum only clear interiors for quantities.
        rects = [zone["rect_mm"] for zone in zones]
        heights = {zone["dimensions"]["height"] for zone in zones}
        sizes = {key: sum(zone["dimensions"][key] for zone in zones) for key in ("area", "volume")}
        for i, key in enumerate(("width", "depth")):
            sizes[key] = (max(r[i+2] for r in rects) - min(r[i] for r in rects)) / 1000
        if len(heights) == 1:
            sizes["height"] = heights.pop()
        payload.update(dimensions=sizes, combined=True)
    payload["unscaled"] = not (data.get("scale") or {}).get("check_count")
    if room:
        worst = max((data["sections"][room[k]] for k in "xyz"), key=lambda s:s["mad_mm"])
        if worst["mad_mm"] > 20:
            payload["check"] = f"Check {worst['axis'].upper()} on site. Spread across patches (MAD) {worst['mad_mm']:.0f} mm."
    check = data["quality"]["dimensions"]
    issues = quality.wall_issues(data["quality"]["surfaces"])
    if issues:
        payload["check"] = quality.wall_warning(issues[0]) + " " + payload.get("check", "")
    if check["state"] in ("inconclusive", "exceeded"):
        payload["check"] = data["quality"]["next_action"] + " " + payload.get("check", "")
    return payload, solids


def preview(case, data, sample):
    """Render the proposed geometry in memory. Never create an approval or a CAD scene on disk."""
    rows = sample.rows
    bounds = [fn(p[k] for p in rows) for fn in (min, max) for k in range(3)]
    volume = dict(total=sample.count, count=len(rows), colored=len(rows[0]) == 6,
                  cloud=base64.b64encode(b"".join(map(encode_point, rows))).decode(),
                  slice=sum(data["config"]["slice_mm"])/2, preview=True)
    if "room" in data["config"] or "layout" in data["config"]:
        payload, _ = pack(case, data, build.room_scene(data), volume)
    else:
        doc = {"items": []}
        if (case / "details.json").is_file():
            doc.update(scene.read_record(case / "details.json"))
        items, photos, _ = inventory(case, doc, bounds)
        payload = dict(title="Scan preview", items=items, photos=photos, bounds=bounds,
                       frame=bounds, boxes=[], unscaled=True, **volume)
        payload["spaces"] = spaces(data["config"], payload["bounds"])
    payload["iteration"] = data["iteration"]
    payload["lang"] = data["iteration"]["lang"]
    payload["walls"] = []
    doc = scene.read_record(case / "details.json") if (case / "details.json").exists() else {}
    budget = 60_000_000 - sum(len(uri.split(",")[1]) * 3 // 4 for uri in payload["photos"])
    for shot in doc.get("wall_photos", []):
        uri, size = photo(case / "photos", shot["file"], budget)
        payload["walls"].append([shot["wall"], uri])
        budget -= size
    return render(payload)


def embed_rhino(payload, solids):
    """Use exactly the solids drawn in this view. Only embed an archive that reopens."""
    import export_rhino
    with tempfile.TemporaryDirectory() as root:
        source, target = Path(root) / "parts.json", Path(root) / "room.3dm"
        source.write_text(json.dumps(solids, allow_nan=False), encoding="utf-8")
        export_rhino.export(str(source), str(target))
        payload["download3dm"] = base64.b64encode(target.read_bytes()).decode("ascii")


def demo_html(with_3dm=False):
    # Fixed fictional inputs. No receipt is created or accepted by this shortcut.
    with tempfile.TemporaryDirectory() as root:
        case = Path(root) / "room"
        review.demo(case)
        data = review.inspect(case)
        payload, solids = pack(case, data, build.room_scene(data))
        if with_3dm:
            embed_rhino(payload, solids)
        return render(payload)


def save(path, html):
    scene.publish_new_file(path, ".html", lambda tmp: tmp.write_text(html, encoding="utf-8"))


def create(case, out, model=None, scene_out=None, *, with_3dm=False):
    model = model or case / "model"
    receipt = scene.read_record(model / "verified.json")
    data = review.inspect(case)
    if receipt.get("review_id") != data["review_id"]:
        raise ValueError("The scan or survey changed. Repeat the review.")
    build.verify(data, receipt["decision"])
    if not (model / "scene.json").is_file():
        raise ValueError("Only a section was reviewed. Add measured sections and a room recipe "
                         "or supply an aligned custom scene before packing the viewer.")
    shell = scene.read_record(model / "scene.json")
    if ("room" in data["config"] or "layout" in data["config"]) and shell != build.room_scene(data):
        raise ValueError("The room model does not match the reviewed geometry. Rebuild the scene.")
    if shell.get("review_id") != data["review_id"]:
        raise ValueError("Use the model from the same review")
    payload, enriched = pack(case, data, shell)
    report = case / "report.json"
    if report.is_file() and not report.is_symlink():
        last = scene.read_record(report)
        if last.get("review_id") == data["review_id"] and last.get("iteration", {}).get("lang") == "pl":
            payload["lang"] = "pl"
    if review.inventory_id(case) != data["inventory_id"]:
        raise ValueError("Inventory changed during packing. Retry.")
    if receipt.get("inventory_id") != data["inventory_id"]:
        payload["changed"] = True
        print("Details or photos changed after the geometry review. Check the inventory again.")
    if review.fingerprint(review.inputs(case)) != data["review_id"]:
        raise ValueError("Inputs changed during packing. Repeat the review.")
    scene.check_new_output(out, ".html")
    if with_3dm:
        embed_rhino(payload, enriched)
    if scene_out:
        scene.publish_new_file(scene_out, ".json", lambda tmp: tmp.write_text(
            json.dumps(enriched, indent=2, allow_nan=False) + "\n", encoding="utf-8"))
    save(out, render(payload))
    if payload["pending"]:
        print("Still to locate:", ", ".join(payload["pending"]))
    print(f'{len(payload["items"])} items, {len(payload["photos"])} images, '
          f'{payload["count"]:,} of {payload["total"]:,} points. Keep this page private.')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--demo", action="store_true", help="Use only the bundled fictional example")
    source.add_argument("case", nargs="?", type=Path)
    parser.add_argument("--approval", type=Path, help="Build and pack a new model from the human review download")
    parser.add_argument("--out", type=Path, help="New HTML path, default CASE/room.html or ./room.html")
    parser.add_argument("--with-3dm", action="store_true", help="Embed a checked Rhino download in the finished page")
    parser.add_argument("--model", type=Path, help="Folder from build.py, default CASE/model")
    parser.add_argument("--scene-out", type=Path, help="Optional new JSON scene with detail solids for CAD")
    args = parser.parse_args()
    out = args.out or (args.case or Path.cwd()) / "room.html"
    try:
        if args.with_3dm and importlib.util.find_spec("rhino3dm") is None:
            parser.error("Use an interpreter with rhino3dm or omit --with-3dm for an HTML-only walkthrough.")
        if args.demo:
            if args.model or args.scene_out or args.approval:
                parser.error("--demo only accepts --out and --with-3dm")
            save(out, demo_html(args.with_3dm))
        else:
            if args.approval:
                scene.check_new_output(out, ".html")
                model = args.model or args.case / "model"
                build.build(args.case, args.approval, model, require_geometry=True)
                args.scene_out = args.scene_out or model / "detailed.json"
            create(args.case, out, args.model, args.scene_out, with_3dm=args.with_3dm)
    except (OSError, ValueError, TypeError, IndexError, KeyError, OverflowError, csv.Error, struct.error) as exc:
        parser.error(str(exc))
    print("Open", out.resolve().as_uri())


if __name__ == "__main__":
    main()
