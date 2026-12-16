"""Local support for geometry, control distances and requested details.

Use the same bounded sample as intake. Nothing here certifies dimensions.
"""

import math
import statistics
from collections import defaultdict
from itertools import combinations

from cloud import finite

FACE_BAND_MM = 60
SQUARE_MM = 20


def faces(rows, axis):
    """Rank opposing planes by occupied area, not density on the nearest object."""
    u, v = [k for k in range(3) if k != axis]
    grid = defaultdict(set)
    for p in rows:
        grid[round(p[axis] / 40)].add((math.floor(p[u] / 250), math.floor(p[v] / 250)))
    coverage = {
        k: len(a | grid.get(k - 1, set()) | grid.get(k + 1, set()))
        for k, a in grid.items()
    }
    ranked = sorted(coverage, key=lambda k: (coverage[k], len(grid[k])), reverse=True)
    values = sorted(p[axis] for p in rows)
    lo, hi = values[len(rows) // 10], values[-1 - len(rows) // 10]
    candidates = []
    for k in ranked:
        if coverage[k] >= 12 and all(abs(k - j) > 5 for j in candidates):
            candidates.append(k)
            if len(candidates) == 12:
                break
    minimum = 1750 if axis == 2 else 850
    pairs = [
        (a, b)
        for a, b in combinations(sorted(candidates), 2)
        if (b - a) * 40 >= minimum and a * 40 < lo + 300 and b * 40 > hi - 300
    ]
    if not pairs:
        return None
    a, b = max(pairs, key=lambda pair: coverage[pair[0]] * coverage[pair[1]])
    return [
        round(statistics.median(p[axis] for p in rows if abs(p[axis] - k * 40) < 65))
        for k in (a, b)
    ]


def wall_tolerance(value):
    mm = finite([value], 1)[0]
    if not 0 < mm < FACE_BAND_MM:
        raise ValueError(
            f"wall_tolerance_mm must be positive and below {FACE_BAND_MM} mm"
        )
    return mm


def patch_supported(squares):
    """A single scan line can cover many squares but cannot support a surface."""
    if len(squares) < 4:
        return False
    xs, ys = zip(*squares)
    mid_x = (min(xs) + max(xs)) / 2
    mid_y = (min(ys) + max(ys)) / 2
    return len({(x > mid_x, y > mid_y) for x, y in squares}) == 4


def wall_fit(face, deviations, dx, dy, limit, min_squares):
    """Compare local medians so a short step cannot disappear in a long wall."""
    values = sorted(deviations.values())
    n = len(values)
    eligible = face["eligible"]
    # After both margins, a narrow pier may not even span two square columns.
    if (
        min(hi - lo for lo, hi in (face["u_mm"], face["v_mm"]))
        <= 2 * FACE_BAND_MM + SQUARE_MM
    ):
        eligible = 0
    over = sum(value > limit for value in values) if limit is not None else None
    if not eligible:
        state = "not_assessable"
    elif over:
        state = "exceeded"
    elif not n or n < eligible:
        state = "inconclusive"
    else:
        state = "compared" if limit is None else "within"
    result = {
        "name": face["name"],
        "axis": face["axis"],
        "offset_mm": face["offset_mm"],
        "u_mm": face["u_mm"],
        "v_mm": face["v_mm"],
        "state": state,
        "tolerance_mm": limit,
        "measured": n,
        "min_squares": min_squares,
        "eligible": eligible,
        "over_limit": over,
        "median_mm": None,
        "p95_mm": None,
        "worst_mm": None,
    }
    if n:
        i, j = max(deviations, key=deviations.get)
        result.update(
            median_mm=statistics.median(values),
            p95_mm=values[math.ceil(0.95 * n) - 1],
            worst_mm=values[-1],
            worst_u_mm=[i * dx, (i + 1) * dx],
            worst_v_mm=[j * dy, (j + 1) * dy],
        )
    return result


def surface(
    rows, name, axis, offset, u, v, gaps=(), *, wall=False, limit=None, opposite=None
):
    """Count spatially distinct hits in a narrow band around one proposed face."""
    a, b = [k for k in range(3) if k != axis]
    # Bound the grid even on a poorly cropped survey.
    step = max(250, (u[1] - u[0]) / 128, (v[1] - v[0]) / 128)
    nx, ny = (max(1, math.ceil((hi - lo) / step)) for lo, hi in (u, v))
    dx, dy = (u[1] - u[0]) / nx, (v[1] - v[0]) / ny
    cells = defaultdict(set)
    distances = defaultdict(lambda: defaultdict(list))
    # A layout gap is a solid junction. Keep its perpendicular returns out of fit.
    pad = FACE_BAND_MM if opposite is not None else 0
    for p in rows:
        distance = abs(p[axis] - offset)
        if distance > FACE_BAND_MM or not (u[0] <= p[a] < u[1] and v[0] <= p[b] < v[1]):
            continue
        # A thin partition can put both faces in the same search band.
        if opposite is not None and distance > abs(p[axis] - opposite):
            continue
        x, y = p[a] - u[0], p[b] - v[0]
        key = min(nx - 1, int(x / dx)), min(ny - 1, int(y / dy))
        square = int(x / SQUARE_MM), int(y / SQUARE_MM)
        if len(cells[key]) < 3:
            cells[key].add(square)
        # Perpendicular returns, floor and ceiling can support the map at an edge.
        if not wall or min(x, y, u[1] - p[a], v[1] - p[b]) <= FACE_BAND_MM:
            continue
        if not any(
            l - pad <= x < r + pad and bottom - pad <= y < top + pad
            for l, r, bottom, top in gaps
        ):
            distances[key][square].append(distance)
    grid = []
    deviations = {}
    for j in reversed(range(ny)):
        row = ""
        for i in range(nx):
            x, y = (i + 0.5) * dx, (j + 0.5) * dy
            if any(l <= x < r and bottom <= y < top for l, r, bottom, top in gaps):
                row += "-"
            else:
                row += "1" if len(cells.get((i, j), ())) >= 3 else "0"
                squares = distances.get((i, j))
                if squares and patch_supported(squares):
                    deviations[i, j] = statistics.median(
                        map(statistics.median, squares.values())
                    )
        grid.append(row)
    covered = sum(r.count("1") for r in grid)
    eligible = nx * ny - sum(r.count("-") for r in grid)
    middle = "".join(row[1:-1] for row in grid[1:-1])
    face = {
        "edge_only": covered > 0 and "0" in middle and "1" not in middle,
        "name": name,
        "axis": "xyz"[axis],
        "offset_mm": offset,
        "u_mm": u,
        "v_mm": v,
        "grid": grid,
        "covered": covered,
        "eligible": eligible,
        "percent": round(100 * covered / eligible, 1) if eligible else None,
    }
    if wall:
        weakest = min((len(distances[key]) for key in deviations), default=None)
        face["wall_fit"] = wall_fit(face, deviations, dx, dy, limit, weakest)
        face["deviations_mm"] = [
            [deviations.get((i, j)) for i in range(nx)] for j in reversed(range(ny))
        ]
    return face


def junctions(layout, axis, offset, side, u, v):
    """Project adjoining walls onto the face, including hidden corner extensions."""
    along = 1 - axis
    for other in layout:
        if other["layer"] != "Walls" or abs(other[side][axis] - offset) > 1e-6:
            continue
        lo, hi = other["min"], other["max"]
        if max(lo[along], u[0]) < min(hi[along], u[1]) and max(lo[2], v[0]) < min(
            hi[2], v[1]
        ):
            yield lo[along] - u[0], hi[along] - u[0], lo[2] - v[0], hi[2] - v[0]


def surfaces(rows, data):
    cfg = data["config"]
    limit = (
        wall_tolerance(cfg["wall_tolerance_mm"]) if "wall_tolerance_mm" in cfg else None
    )
    if "layout" in cfg:
        for box in cfg["layout"]:
            lo, hi, name = box["min"], box["max"], box["id"]
            x, y, z = list(zip(lo, hi))
            if box["layer"] == "Slabs":
                yield surface(rows, name, 2, z[1], x, y)
            else:
                axis = 0 if x[1] - x[0] < y[1] - y[0] else 1
                u = y if axis == 0 else x
                sides = (
                    surface(
                        rows,
                        name,
                        axis,
                        d,
                        u,
                        z,
                        list(junctions(cfg["layout"], axis, d, side, u, z)),
                        wall=True,
                        limit=limit,
                        opposite=opposite,
                    )
                    for d, opposite, side in (
                        (lo[axis], hi[axis], "max"),
                        (hi[axis], lo[axis], "min"),
                    )
                )
                face = max(sides, key=lambda s: s["covered"])
                face["wall_fit"]["other_side_assessed"] = False
                yield face
        return

    room = cfg.get("room")
    if room:
        x, y, z = [
            (data["sections"][room[a]]["low_mm"], data["sections"][room[a]]["high_mm"])
            for a in "xyz"
        ]
    else:
        # Probe a rejected rectangle only for diagnosis. Never turn it into a recipe.
        z = faces(rows, 2)
        if not z:
            return
        walls = [p for p in rows if z[0] + 200 < p[2] < z[1] - 160]
        if len(walls) < 300:
            return
        x, y = faces(walls, 0), faces(walls, 1)
        if not x or not y:
            return
    for axis, pair, along, labels in [
        (0, x, y, ("West", "East")),
        (1, y, x, ("South", "North")),
    ]:
        for offset, label in zip(pair, labels):
            gaps = [
                (o["at_mm"], o["at_mm"] + o["width_mm"], o["bottom_mm"], o["top_mm"])
                for o in (room or {}).get("openings", [])
                if o["wall"] == label.lower()
            ]
            yield surface(
                rows, label, axis, offset, along, z, gaps, wall=bool(room), limit=limit
            )
    yield surface(rows, "Floor", 2, z[0], x, y)
    yield surface(rows, "Ceiling", 2, z[1], x, y)


def wall_checks(surfaces):
    return [f["wall_fit"] for f in surfaces if "wall_fit" in f]


def wall_issues(surfaces):
    issues = [
        fit
        for fit in wall_checks(surfaces)
        if fit["state"] in ("inconclusive", "exceeded", "not_assessable")
    ]
    return sorted(
        issues,
        key=lambda fit: (fit["state"] == "exceeded", fit["worst_mm"] or 0),
        reverse=True,
    )


def wall_warning(fit):
    if fit["state"] == "not_assessable":
        return (
            f"{fit['name']} has no usable wall patch after edge and opening exclusions. "
            "Check the face in a section."
        )
    if fit["state"] == "exceeded":
        start, end = fit["worst_u_mm"]
        return (
            f"{fit['name']} wall exceeds the {fit['tolerance_mm']:g} mm limit. "
            f"Worst local median {fit['worst_mm']:.1f} mm, {start:.0f}–{end:.0f} mm along the face. "
            "Check the surface in a second cut and a photo."
        )
    return (
        f"{fit['name']} wall fit is inconclusive. Measured {fit['measured']} of "
        f"{fit['eligible']} cells. Inspect missing areas and openings."
    )


def tolerance(value):
    mm = finite([value], 1)[0]
    if mm <= 0:
        raise ValueError("check_tolerance_mm must be positive")
    return mm


def unusual_height(config, sections):
    if "room" not in config:
        return False
    x, y, h = [
        round(s["high_mm"] - s["low_mm"])
        for s in (sections[config["room"][k]] for k in "xyz")
    ]
    return h > 3500 or h >= max(x, y) or h < 1900


def weak_checks(config, sections, readings, checks):
    """Keep raw deltas visible even when the station cannot support a decision."""
    specs = {s["id"]: s for s in config.get("sections", [])}
    room = config.get("room", {})
    used = {room[k] for k in "xyz" if k in room}
    used.update(r["id"] for r in readings if r["role"] == "fit")
    for reading in checks:
        key = reading["id"]
        if key not in sections:
            continue  # Externally supplied scan distance. Verify its station manually.
        sec, spec = sections[key], specs[key]
        fields = ("axis", "faces_mm", "patch_mm")
        if any(all(spec[k] == specs[j][k] for k in fields) for j in used if j in specs):
            yield f"{key} reuses a construction or fit section. Measure a separate patch at the tape line."
        elif sec["pairs"] < 6:
            yield f"{key} has too little support ({sec['pairs']} of 6 required pairs). Check both ends of this tape line."
        elif sec["mad_mm"] > min(20, config.get("check_tolerance_mm", 20)):
            yield f"{key} has a spread of {sec['mad_mm']:.1f} mm MAD. Check the finishes at this station."
        elif room and spec["axis"] != "z" and reading.get("height_mm"):
            height = float(reading["height_mm"]) + sections[room["z"]]["low_mm"]
            bottom, top = spec["patch_mm"][2:]
            if not bottom <= height < top:
                yield f"{key} misses the recorded tape height. Move the patch to that height."
        used.add(key)


def dimensions(config, scale, sections=None):
    limit = (
        tolerance(config["check_tolerance_mm"])
        if "check_tolerance_mm" in config
        else None
    )
    readings = (scale or {}).get("rows", [])
    checks = [r for r in readings if r["role"] == "check"]
    reasons = list(weak_checks(config, sections or {}, readings, checks))
    result = {
        "state": "unchecked",
        "count": len(checks),
        "tolerance_mm": limit,
        "reasons": reasons,
    }
    if checks:
        worst = max(checks, key=lambda r: abs(r["delta_mm"]))
        delta = worst["delta_mm"]
        state = (
            "compared"
            if limit is None
            else ("exceeded" if abs(delta) > limit else "within")
        )
        result.update(
            state="inconclusive" if reasons else state,
            worst_id=worst["id"],
            worst_delta_mm=delta,
            mae_mm=scale["check_mae_mm"],
        )
    return result


def located(item):
    if "opening_id" in item:
        return bool(item["opening_id"])
    if "at_mm" in item:
        finite(item["at_mm"], 3)
        return True
    if item.get("wall") and "offset_mm" in item and "height_mm" in item:
        finite([item["offset_mm"], item["height_mm"]], 2)
        return True
    return False


def detail_counts(requested, document):
    """Report what was recorded. No semantic recognition or independent confirmation."""
    if not isinstance(requested, list) or not all(
        isinstance(k, str) and k.strip() for k in requested
    ):
        raise ValueError("requested must be a list of detail categories")
    unresolved = document.get("unresolved", {})
    if not isinstance(unresolved, dict) or any(
        k not in requested or type(n) is not int or n < 1 for k, n in unresolved.items()
    ):
        raise ValueError(
            "unresolved must map requested categories to positive integer counts"
        )
    result = []
    items = document.get("items", [])
    recorded = list(dict.fromkeys(str(i["kind"]) for i in items if i.get("kind")))
    for kind in requested or recorded:
        group = [
            obj
            for obj in items
            if str(obj.get("kind", "")).strip().casefold() == kind.casefold()
        ]
        counts = {
            status: sum(it.get("status") == status and located(it) for it in group)
            for status in ("measured", "inferred", "assumed")
        }
        unknown = len(group) - sum(counts.values())
        result.append(
            dict(
                kind=kind,
                records=len(group),
                with_photo=sum(bool(it.get("photos")) for it in group),
                unresolved=max(unknown, unresolved.get(kind, 0)),
                **counts,
            )
        )
    return result


def assess(rows, data, document):
    cfg = data["config"]
    scope = "room" if "room" in cfg else "layout" if "layout" in cfg else "section"
    faces_seen = list(surfaces(rows, data))
    weakest = min(
        (s for s in faces_seen if s["eligible"]),
        key=lambda s: s["percent"],
        default=None,
    )
    checks = dimensions(cfg, data["scale"], data["sections"])
    details = detail_counts(cfg.get("requested", []), document)
    flags = []
    unique = len(set(rows))
    slice_cells = len(
        {(math.floor(x / 50), math.floor(y / 50)) for x, y in data["points"]}
    )
    if unusual_height(cfg, data["sections"]):
        flags.append(
            "Unusual height. Confirm the up axis, units and clear height first."
        )
    if not faces_seen:
        flags.append(
            "No complete set of planes. Check the up axis, floor and ceiling, then try another cut."
        )
    flags.extend(wall_warning(fit) for fit in wall_issues(faces_seen))
    for face in faces_seen:
        if face["edge_only"]:
            flags.append(
                f"{face['name']} has support only at the edges. Check the centre in a vertical section before using this face."
            )
        elif not face["eligible"]:
            flags.append(
                f"{face['name']} has no cells outside the proposed openings. Check the opening dimensions."
            )
    if weakest and weakest["percent"] < 50 and not weakest["edge_only"]:
        advice = (
            "Check a vertical section and a clear patch away from the perimeter."
            if weakest["axis"] == "z"
            else "Check for a doorway, recess or obstruction in a second slice and a photo."
        )
        flags.append(
            f"{weakest['name']} has {weakest['percent']:g}% coverage. {advice}"
        )
    if scope == "section":
        flags.append(
            "Section only. Check the crop and trace the actual wall faces before modeling."
        )
    if unique < len(rows) * 0.9:
        flags.append(
            f"Only {100 * unique / len(rows):.1f}% distinct XYZ positions in the sample. Check for duplicate points."
        )
    for name, section in data["sections"].items():
        if section["pairs"] < 6:
            flags.append(
                f"{name} has only {section['pairs']} opposing pairs. Check a wider clear patch."
            )
        if section["mad_mm"] > 20:
            span = {"x": "width", "y": "depth", "z": "height"}[section["axis"]]
            flags.append(
                f"The {span} varies across the room ({name}, spread {section['mad_mm']:.1f} mm MAD). "
                f"Check the {span} in two clear places on the same finishes."
            )
    for gap in data.get("openings", []):
        if gap["hits"] != 0:
            issue = (
                "points in the opening"
                if gap["hits"]
                else "no usable section through the opening"
            )
            flags.append(
                f"{gap['id']} has {issue}. Compare a wall photo with a cut between sill and head."
            )
    if checks["reasons"]:
        action = checks["reasons"][0] + " The dimension check is inconclusive."
    elif checks["state"] == "exceeded":
        action = (
            f"Recheck {checks['worst_id']} at the marked endpoints. "
            f"Scan minus tape is {checks['worst_delta_mm']:+.1f} mm, "
            f"outside the ±{checks['tolerance_mm']:g} mm limit."
        )
    elif flags:
        action = flags[0]
    elif not checks["count"]:
        action = "Measure one clear span and mark both endpoints. Keep it separate from fitting."
    else:
        missing = next(
            (
                d
                for d in details
                if not d["records"] or d["unresolved"] or d["with_photo"] < d["records"]
            ),
            None,
        )
        action = (
            f"Check {missing['kind']} against a wall photo and a close-up. Confirm the corner and height."
            if missing
            else "Compare the entrance, wall faces and openings before approval."
        )
    geometry = (
        "section_only" if scope == "section" else ("inspect" if flags else "review")
    )
    return {
        "scope": scope,
        "geometry": geometry,
        "sample_points": len(rows),
        "unique_xyz": unique,
        "slice_cells": slice_cells,
        "surfaces": faces_seen,
        "flags": flags,
        "dimensions": checks,
        "details": details,
        "next_action": action,
    }
