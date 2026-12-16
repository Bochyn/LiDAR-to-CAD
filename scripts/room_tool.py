"""Agent command line for a repeatable, private 3D review. It cannot approve or export."""
import argparse
import contextlib
import csv
import hashlib
import io
import json
from pathlib import Path
import struct
import sys

import cloud
import prepare
import quality
import review
import viewer
from scene import read_record


def brief(case, report):
    q = report["quality"]
    sheet = case / "agent-views.png"
    if (sheet.is_symlink() or not sheet.is_file() or sheet.stat().st_size > 5_000_000 or
            hashlib.sha256(sheet.read_bytes()).hexdigest() != report.get("inspection", {}).get("sha256")):
        raise ValueError("The private inspection sheet needs an update.")
    return {
        "review": str((case / "review.html").resolve()),
        "inspection": dict(report["inspection"], path=str(sheet.resolve())),
        "review_id": report["review_id"][:10],
        "inventory_id": (report["inventory_id"] or "")[:10],
        "view": "cloud" if q["geometry"] == "section_only" else "cloud+proposal",
        "iteration": report["iteration"],
        "source_points": report["count"],
        "axes": report["axis_note"],
        "checks": q["dimensions"],
        "wall_checks": quality.wall_checks(q["surfaces"]),
        "warnings": q["flags"],
        "details": q["details"],
    }


def status(case):
    path = case / "report.json"
    if not path.is_file() or path.is_symlink() or not (case / "review.html").is_file():
        raise ValueError("No current review. Use update for an existing survey or start for a new scan.")
    report = read_record(path)
    if ("iteration" not in report or review.fingerprint(review.inputs(case)) != report["review_id"]
            or review.inventory_id(case) != report.get("inventory_id")):
        raise ValueError("This review is outdated. Run update before showing it.")
    return brief(case, report)


def update(case, *, photo=None, wall=None, item=None, **guidance):
    if (photo is not None) != bool(wall or item) or (wall and item):
        raise ValueError("Use --photo with either --wall or --item")
    if guidance.get("request_confirmation") and photo:
        raise ValueError("Show the new photo in a normal update before asking for confirmation")
    if not photo:
        return brief(case, review.prepare(case, **guidance))
    path, folder = case / "details.json", case / "photos"
    if path.is_symlink() or folder.is_symlink() or photo.is_symlink() or not photo.is_file():
        raise ValueError("Use regular local files and folders")
    if photo.stat().st_size > 5_000_000 or photo.suffix.lower() not in (".png", ".jpg", ".jpeg"):
        raise ValueError("Send an oriented PNG or JPEG copy up to 5 MB without EXIF/XMP")
    raw = photo.read_bytes()
    mime = review.image_type(raw, photo.name)
    suffix = ".png" if mime == "png" else ".jpg"
    name = hashlib.sha256(raw).hexdigest() + suffix
    original = path.read_text(encoding="utf-8") if path.is_file() else None
    doc = read_record(path) if original is not None else {"title": case.name, "items": []}
    if item:
        obj = next((o for o in doc["items"] if o["id"] == item), None)
        if not obj:
            raise ValueError("Unknown ID. Record the observed item in details.json first.")
        shots = obj.setdefault("photos", [])
    else:
        shots = doc.setdefault("wall_photos", [])
    shot = {"file": name}
    if wall:
        shot["wall"] = wall
    if not any(s.get("file") == name and s.get("wall") == wall for s in shots):
        shots.append(shot)
    folder.mkdir(exist_ok=True)
    target = folder / name
    if target.is_symlink() or (target.exists() and target.read_bytes() != raw):
        raise ValueError("Photo copy conflict")
    if not target.exists():
        with target.open("xb") as stream:
            stream.write(raw)
    viewer.photo(folder, name, 5_000_000)
    body = json.dumps(doc, ensure_ascii=False, indent=2, allow_nan=False) + "\n"
    if original is not None and doc == json.loads(original):
        return brief(case, review.prepare(case, **guidance))
    review.replace(path, body)
    try:
        return brief(case, review.prepare(case, **guidance))
    except Exception:
        if path.read_text(encoding="utf-8") == body:
            if original is None:
                path.unlink()
            else:
                review.replace(path, original)
        raise


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    start = commands.add_parser("start", help="Inspect one scan in a new private case")
    start.add_argument("scan", type=Path)
    start.add_argument("--up", required=True, choices=list("xyz"))
    start.add_argument("--units", required=True, choices=list(cloud.UNITS))
    start.add_argument("--want", action="append", default=[])
    start.add_argument("--home", action="store_true", help="Keep a connected multi-room scan intact. Skip the single-room fit.")
    prepare.add_tolerances(start)
    edit = commands.add_parser("update", help="Refresh the same review after evidence or survey edits")
    edit.add_argument("--photo", type=Path)
    edit.add_argument("--request-confirmation", action="store_true",
                      help="After inspecting the latest view, invite the person to decide. Never grants approval.")
    group = edit.add_mutually_exclusive_group()
    group.add_argument("--wall", choices=["north", "south", "west", "east"])
    group.add_argument("--item", help="Existing detail ID")
    for cmd in (start, edit):
        cmd.add_argument("--lang", choices=["en", "pl"], help="Remember the person's interface language")
        cmd.add_argument("--focus-wall", choices=["north", "south", "west", "east", "none"],
                         help="Which wall the next request concerns, independent of the photo just supplied")
        cmd.add_argument("--ask", help="One specific next action in the person's language")
        cmd.add_argument("--change", help="Briefly explain what changed")
    for cmd in (start, edit, commands.add_parser("status", help="Read the current handoff as JSON")):
        cmd.add_argument("case", type=Path)
    a = parser.parse_args()
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            if a.action == "start":
                result = brief(a.case, prepare.start(a.scan, a.case, a.units, a.up, a.want,
                                                     a.tolerance_mm, wall_tolerance_mm=a.wall_tolerance_mm,
                                                     home=a.home, lang=a.lang,
                                                     focus_wall=a.focus_wall, ask=a.ask, change=a.change))
            elif a.action == "update":
                result = update(a.case, ask=a.ask, change=a.change, photo=a.photo, item=a.item,
                                wall=a.wall, lang=a.lang, focus_wall=a.focus_wall,
                                request_confirmation=a.request_confirmation)
            else:
                result = status(a.case)
        print(json.dumps(result, ensure_ascii=False, allow_nan=False))
    except (OSError, ValueError, TypeError, IndexError, KeyError, OverflowError, csv.Error, struct.error) as exc:
        print(json.dumps({"error": str(exc)}), file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
