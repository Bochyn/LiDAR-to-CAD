"""Prepare an offline review of a local survey. No third-party modules."""
import argparse
import base64
import csv
import hashlib
import json
import os
import runpy
import shutil
import struct
import tempfile
from pathlib import Path

from check_scale import compare, positive
from cloud import Sample, finite, survey
import quality
from scene import read_record
from room import room_scene

HERE = Path(__file__).resolve().parent


def logo_uri():
    return "data:image/png;base64," + base64.b64encode((HERE.parent / "docs/logo.png").read_bytes()).decode()


def demo(case):
    src = HERE.parent / "examples" / "room"
    case.mkdir(parents=True, exist_ok=False)
    for name in ("measurements.csv", "survey.json", "plan.png", "details.json"):
        shutil.copyfile(src / name, case / name)
    shutil.copytree(src / "photos", case / "photos")
    runpy.run_path(str(src / "generate.py"))["generate"](case / "scan.ply")


def inputs(case):
    def one(names, required=False):
        paths = [case / n for n in names if (case / n).is_file()]
        if len(paths) > 1 or (not paths and required):
            raise ValueError(f"Expected one of {', '.join(names)} in {case}")
        return paths[0] if paths else None

    return (one(["survey.json"], True), one(["scan.ply", "scan.xyz"], True),
            one(["plan.png", "plan.jpg", "plan.jpeg"]), one(["measurements.csv"]))


def fingerprint(paths):
    digest = hashlib.sha256(b"lidar-to-cad/review-v1\n")
    for path in paths:
        if path:
            block = hashlib.sha256()
            with path.open("rb") as f:
                for chunk in iter(lambda: f.read(1024 * 1024), b""):
                    block.update(chunk)
            digest.update(path.name.encode() + b"\0" + block.digest())
    return digest.hexdigest()


def check_metadata(data, name):
    if any(k in data for k in (b"Exif\0\0", b"eXIf", b"ns.adobe.com/x", b"XML:com.adobe.xmp", b"<x:xmpmeta")):
        raise ValueError(f"Apply orientation and export a copy without EXIF or XMP first: {name}")


def image_type(data, name):
    if data.startswith(b"\xff\xd8\xff") and data.endswith(b"\xff\xd9"):
        mime = "jpeg"
    elif data.startswith(b"\x89PNG\r\n\x1a\n") and data.endswith(b"IEND\xaeB\x60\x82"):
        mime = "png"
    else:
        raise ValueError(f"Invalid image signature: {name}")
    check_metadata(data, name)
    return mime


def inventory_id(case, document=None):
    """Fingerprint only referenced copies. The geometry review remains valid after edits."""
    path = case / "details.json"
    if not path.is_file():
        return None
    photos = case / "photos"
    if path.is_symlink() or photos.is_symlink():
        raise ValueError("Use local copies of the inventory and photos")
    names = set()
    if document is None:
        document = read_record(path)
    if not isinstance(document.get("items", []), list):
        raise ValueError("Use an items list in details.json")
    wall_photos = document.get("wall_photos", [])
    if not isinstance(wall_photos, list) or not all(
        isinstance(shot, dict) and shot.get("wall") in ("north", "east", "south", "west")
        for shot in wall_photos
    ):
        raise ValueError("Wall photos need a local wall name and filename")
    for item in [*document.get("items", []), {"photos": wall_photos}]:
        if not isinstance(item, dict):
            raise ValueError("Each item must be an object")
        for shot in item.get("photos", []):
            name = shot.get("file") if isinstance(shot, dict) else None
            if not isinstance(name, str) or Path(name).name != name or name in ("", ".."):
                raise ValueError("Expected a local photo filename")
            copy = photos / name
            if copy.is_symlink() or not copy.is_file() or copy.stat().st_size > 5_000_000:
                raise ValueError(f"Expected a local photo copy up to 5 MB: {name}")
            names.add(name)
    return fingerprint([path, *(photos / name for name in sorted(names))])


def validate_anchors(anchors):
    if not isinstance(anchors, list):
        raise ValueError("Expected a list of anchor pairs")
    ids = set()
    for pair in anchors:
        if not isinstance(pair, dict) or pair.get("role") not in ("fit", "check"):
            raise ValueError("Each anchor needs a fit or check role")
        key = pair.get("id")
        if not isinstance(key, str) or not key.strip() or key in ids:
            raise ValueError("Each anchor needs a unique text ID")
        ids.add(key)
        finite(pair["plan_px"], 2)
        finite(pair["scan_mm"], 2)


def room_checks(room, sections, scale):
    """Compare proposed clear spans with other stations across the same two faces."""
    if not isinstance(room, dict):
        raise ValueError("room must be an object")
    for axis in "xyz":
        if room.get(axis) not in sections or sections[room[axis]]["axis"] != axis:
            raise ValueError(f"room.{axis} must name a section measured along {axis}")
    for field in ("wall_mm", "slab_mm"):
        positive(room[field], field)
    openings = room.get("openings", [])
    if not isinstance(openings, list) or not all(isinstance(item, dict) for item in openings):
        raise ValueError("room.openings must be a list of objects")
    checks = room.get("checks", [])
    if not isinstance(checks, list) or len(checks) != len(set(checks)):
        raise ValueError("room.checks must be a list of distinct section IDs")
    tape = {r["id"]: r["tape_mm"] for r in (scale or {}).get("rows", []) if r["role"] == "check"}
    result = []
    for key in checks:
        if key not in sections or key in (room["x"], room["y"], room["z"]):
            raise ValueError(f"{key} must name a separate room check section")
        observed = sections[key]
        source = room[observed["axis"]]
        target = sections[source]
        span = target["high_mm"] - target["low_mm"]
        result.append({"id": key, "source": source, "model_mm": span,
                       "model_minus_scan_mm": span - observed["distance_mm"],
                       "model_minus_tape_mm": span - tape[key] if key in tape else None})
    return result


def opening_overlay(data):
    """Check proposed gaps against the displayed section. A closed leaf can also give hits."""
    r = data["config"]["room"]
    x, y, z = (data["sections"][r[k]] for k in "xyz")
    x0, x1 = x["low_mm"], x["high_mm"]
    y0, y1 = y["low_mm"], y["high_mm"]
    low, high = (v - z["low_mm"] for v in data["config"]["slice_mm"])
    data["outline"] = [[x0,y0], [x1,y0], [x1,y1], [x0,y1]]
    data["openings"] = []
    for o in r.get("openings", []):
        offset, width, sill, head = finite([o[k] for k in ("at_mm", "width_mm", "bottom_mm", "top_mm")], 4)
        wall = o["wall"]
        across = wall in ("south", "north")
        axis = 0 if across else 1
        face = {"south": y0, "north": y1, "west": x0, "east": x1}[wall]
        a = (x0 if across else y0) + offset
        b = a + width
        line = [[v, face] if across else [face, v] for v in (a, b)]
        hits = None
        if width > 100 and sill <= low and high <= head:
            hits = sum(a+50 < p[axis] < b-50 and abs(p[1-axis]-face) <= 15 for p in data["points"])
        data["openings"].append({"id":o["id"], "line":line, "hits":hits})


def axis_note(config, sections):
    note = f"Source units {config['units']}. Up axis {config['up'].upper()}."
    if "room" in config:
        lengths = []
        for k in "xyz":
            section = sections[config["room"][k]]
            lengths.append(round(section["high_mm"] - section["low_mm"]))
        x, y, h = lengths
        note += f" Width {x} mm, depth {y} mm, height {h} mm."
        if quality.unusual_height(config, sections):
            note += " Unusual height. Check the up axis and units before continuing."
        else:
            note += " Confirm the height. A wrong up axis can still fit a rectangle."
    return note


def inspect(case, volume=None):
    paths = inputs(case)
    manifest, scan, image, tape = paths
    key = fingerprint(paths)
    config = read_record(manifest)
    validate_anchors(config.get("anchors", []))
    sample = Sample()
    data = survey(scan, config, sample=sample, volume=volume)
    data["review_id"] = key
    inventory = case / "details.json"
    if inventory.is_symlink():
        raise ValueError("Use a local copy of details.json")
    document = read_record(inventory) if inventory.is_file() else {}
    data["inventory_id"] = inventory_id(case, document)
    data["synthetic"] = document.get("synthetic") is True
    data["config"] = config
    data["plan"] = None
    if image:
        if image.is_symlink() or image.stat().st_size > 15_000_000:
            raise ValueError("Use a local plan copy of at most 15 MB")
        content = image.read_bytes()
        typ = image_type(content, image.name)
        if (typ == "png") != (image.suffix == ".png"):
            raise ValueError("Plan file extension must match PNG or JPEG data")
        data["plan"] = f"data:image/{typ};base64," + base64.b64encode(content).decode()
    elif config.get("anchors"):
        raise ValueError("Anchors require a plan image")
    if "max_error_mm" in config:
        positive(config["max_error_mm"], "max_error_mm")
    data["scale"] = compare(tape, data["sections"]) if tape else None
    if "room" in config:
        data["room_checks"] = room_checks(config["room"], data["sections"], data["scale"])
        opening_overlay(data)
    if "room" in config or "layout" in config:
        # Reject impossible openings before asking a person to approve the drawing.
        room_scene(data)
    data["axis_note"] = axis_note(config, data["sections"])
    data["quality"] = quality.assess(sample.rows, data, document)
    if fingerprint(inputs(case)) != key:
        raise ValueError("Inputs changed during analysis. Restart review.")
    return data


def next_request(q, pl, home, missing, wall, seen):
    """Offer one observable action. The agent can replace it with a site-specific request."""
    state = q["dimensions"]["state"]
    if state in ("exceeded", "inconclusive"):
        return ("Sprawdź zaznaczoną odległość jeszcze raz, od tych samych dwóch punktów." if pl else
                "Check the marked distance again between the same two points.")
    if home and q["scope"] == "section":
        return ("Pokaż na skanie, gdzie wchodzi się do mieszkania." if pl else
                "Show me the entrance to your home on the scan.")
    if q["scope"] == "section":
        return ("Pokaż mi na zdjęciu, jak wygląda wejście do pokoju." if pl else
                "Show me a photo of the entrance to the room.")
    if q["flags"]:
        return ("Czy widzisz na modelu ścianę w złym miejscu?" if pl else
                "Is any wall in the wrong place?")
    if missing and wall and not seen:
        return ("Zrób zdjęcie tej ściany od narożnika do narożnika." if pl else
                "Take a photo of this wall from corner to corner.")
    if state == "unchecked":
        return ("Ile jest od podłogi do sufitu przy drzwiach? Jeśli masz miarkę, sprawdź tę wysokość." if pl else
                "If you have a tape measure, how high is the ceiling beside the door?")
    if missing:
        return (f"Pokaż na zdjęciu jeden brakujący element z grupy „{missing[0]}”." if pl else
                f"Show me one missing item in a photo ({missing[0]}).")
    return ("Czy wejście jest we właściwym miejscu?" if pl else "Is the entrance in the right place?")


def iteration(case, data, ask, change, lang=None, focus_wall=None):
    """Keep feedback separate from the geometry and photo fingerprints."""
    path = case / "report.json"
    previous = read_record(path) if path.is_file() and not path.is_symlink() else {}
    prior = previous.get("iteration", {})
    number = prior.get("number", 0)
    if type(number) is not int or number < 0:
        raise ValueError("Invalid previous review number")
    same = all(previous.get(k) == data[k] for k in ("review_id", "inventory_id"))
    q = data["quality"]
    walls = [f for f in q["surfaces"] if f["axis"] != "z" and f["eligible"]]
    weak = min(walls, key=lambda f: f["percent"]) if walls else None
    missing = [g["kind"] for g in q["details"] if not g["records"] or g["unresolved"]
               or g["with_photo"] < g["records"]]
    lang = lang or prior.get("lang", "en")
    if lang not in ("en", "pl"):
        raise ValueError("Choose en or pl for the interface")
    pl = lang == "pl"
    inventory = case / "details.json"
    views = read_record(inventory).get("wall_photos", []) if inventory.is_file() else []
    reuse = same and lang == prior.get("lang", "en")
    wall = None
    if q["scope"] == "room":
        if focus_wall:
            wall = None if focus_wall == "none" else focus_wall.title()
        elif reuse and (not ask or ask == prior.get("ask")):
            wall = prior.get("wall")
        elif weak and not ask and missing and not views and not q["flags"]:
            wall = weak["name"]
    face = next((f for f in walls if f["name"] == wall), None)
    reuse = reuse and wall == prior.get("wall")
    if not ask:
        ask = prior.get("ask") if reuse else None
        ask = ask or next_request(q, pl, data["config"].get("home"), missing, wall, views)
    if not change:
        if same and lang == prior.get("lang", "en"):
            change = prior.get("change", "")
        elif not same and number:
            change = ("Model uwzględnia ostatnią poprawkę." if pl else "Updated the view with your latest change.")
        else:
            change = ""
    for msg in (ask, change):
        if not isinstance(msg, str) or len(msg) > 500:
            raise ValueError("Use brief review messages up to 500 characters")
    unchanged = reuse and ask == prior.get("ask") and change == prior.get("change")
    return dict(number=number if unchanged else number + 1, ask=ask, change=change, missing=missing,
                lang=lang, wall=wall, support=face["percent"] if face else None,
                dimensions=q["dimensions"]["state"], warning=next(iter(q["flags"]), None),
                wall_photos=len(views))


def check_output(path):
    if path.is_symlink() or (path.exists() and (not path.is_file() or path.stat().st_nlink != 1)):
        raise ValueError(f"Expected a regular output file at {path}")


def replace(path, body):
    check_output(path)
    mode = {"mode": "wb"} if isinstance(body, bytes) else {"mode": "w", "encoding": "utf-8"}
    f = tempfile.NamedTemporaryFile(dir=path.parent, delete=False, **mode)
    try:
        with f:
            f.write(body)
        os.replace(f.name, path)
    finally:
        Path(f.name).unlink(missing_ok=True)


def prepare(case, *, ask=None, change=None, lang=None, focus_wall=None):
    # Import here so that reading a report or exporting CAD needs no preview.
    import viewer
    import inspection
    for path in (case / "report.json", case / "review.html", case / "agent-views.png"):
        check_output(path)
    if (case / "agent-views.png").exists():
        report_path = case / "report.json"
        if not report_path.is_file() or "inspection" not in read_record(report_path):
            raise ValueError("Move the unrelated agent-views.png out of this case before updating")
    volume = Sample(360000)
    data = inspect(case, volume)
    data["iteration"] = iteration(case, data, ask, change, lang, focus_wall)
    room = viewer.preview(case, data, volume)
    template = (HERE / "review.html").read_text(encoding="utf-8")
    payload = json.dumps(data, ensure_ascii=True, separators=(",", ":"), allow_nan=False).replace("<", "\\u003c")
    before, after = template.split("__ROOM_FRAME__")
    page = before.replace("__LOGO__", logo_uri()) + room + after.replace("__SURVEY_DATA__", payload)
    report = {k: v for k, v in data.items() if k not in ("plan", "points")}
    report["has_plan"] = bool(data["plan"])
    sheet, report["inspection"] = inspection.sheet(volume.rows, data)
    report["inspection"]["sha256"] = hashlib.sha256(sheet).hexdigest()
    if fingerprint(inputs(case)) != data["review_id"] or inventory_id(case) != data["inventory_id"]:
        raise ValueError("Survey or evidence changed. Run the review again.")
    replace(case / "agent-views.png", sheet)
    replace(case / "report.json", json.dumps(report, indent=2, allow_nan=False))
    replace(case / "review.html", page)
    print(f"{data['count']:,} points, {data['in_slice']:,} in section. Review {data['review_id'][:10]}")
    q = data["quality"]
    print("Geometry", q["geometry"], "· Controls", q["dimensions"]["state"])
    print("Surface support on", q["sample_points"], "sampled points:",
          ", ".join(f'{s["name"]} {s["percent"]:g}%' for s in q["surfaces"] if s["eligible"])
          or "not established")
    print("Next:", data["iteration"]["ask"])
    if not data["plan"]:
        print("Scan only. Ask for a dimensioned plan and a marked orientation.")
    if not data["scale"] or not data["scale"]["check_count"]:
        print("No held-out tape checks. Scale is unverified.")
    print(data["axis_note"])
    print("Open", (case / "review.html").resolve().as_uri())
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("case", nargs="?", type=Path)
    parser.add_argument("--demo", action="store_true", help="Create a new synthetic case (default work/demo)")
    args = parser.parse_args()
    case = args.case or Path("work/demo")
    if not args.demo and not args.case:
        parser.error("Pass a survey directory or --demo")
    try:
        if args.demo:
            if case.exists():
                raise ValueError(f"{case} exists. Reopen review.html, or rerun without --demo.")
            demo(case)
        prepare(case)
    except (OSError, ValueError, TypeError, IndexError, KeyError, OverflowError, csv.Error, struct.error) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
