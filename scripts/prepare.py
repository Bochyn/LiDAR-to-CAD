"""Make a first local review from a single room cloud, without guessing its units."""

import argparse
from collections import Counter, defaultdict
from itertools import combinations
import json
import math
from pathlib import Path
import random
import shutil
import statistics

import cloud
import review


def sample(path, config, limit=50000):
    # A reservoir avoids bias from a scanner that writes its points in time order.
    rng = random.Random(13)
    rows = []
    for i, p in enumerate(cloud.points(path, config)):
        if i < limit:
            rows.append(p)
        else:
            j = rng.randrange(i + 1)
            if j < limit:
                rows[j] = p
    if len(rows) < 3:
        raise ValueError("Too few points. Export the entire room as a point cloud.")
    rng.shuffle(rows)
    return rows


def rotation(degrees):
    a = math.radians(degrees)
    return math.cos(a), math.sin(a)


def yaw(rows):
    # Parallel walls concentrate points into a few narrow projection bins.
    def score(angle):
        c, s = rotation(angle)
        bins = [Counter(), Counter()]
        for x, y, _ in rows:
            bins[0][round((x * c - y * s) / 40)] += 1
            bins[1][round((x * s + y * c) / 40)] += 1
        return sum(n * n + n * b[k + 1] for b in bins for k, n in b.items())

    coarse = max(range(-44, 46, 2), key=score)
    return max((coarse + i / 5 for i in range(-10, 11)), key=score)


def faces(rows, axis):
    """Rank opposing planes by occupied area, not density on the nearest object."""
    u, v = [k for k in range(3) if k != axis]
    grid = defaultdict(set)
    for p in rows:
        grid[round(p[axis] / 40)].add((math.floor(p[u] / 250), math.floor(p[v] / 250)))
    coverage = {
        k: len(a | grid.get(k - 1, set()) | grid.get(k + 1, set())) for k, a in grid.items()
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


def section(axis, spans):
    a, b = spans[axis]
    patch = []
    for k, (lo, hi) in enumerate(spans):
        if k != axis:
            patch.extend([lo + 120, hi - 120])
    return dict(
        id="XYZ"[axis],
        axis="xyz"[axis],
        faces_mm=[a - 75, a + 75, b - 75, b + 75],
        patch_mm=patch,
        min_points=2,
        cell_mm=250,
    )


def weak_wall(rows, spans):
    """Treat a long missing stretch as a reason to inspect, never as a closed wall."""
    for axis, pair in enumerate((("west", "east"), ("south", "north"))):
        lo, hi = spans[1-axis]
        for side, face in zip(pair, spans[axis]):
            bins = [0] * 12
            for p in rows:
                t = (p[1-axis] - lo) / (hi - lo)
                if 0 <= t < 1 and abs(p[axis] - face) <= 90:
                    bins[int(t * len(bins))] += 1
            if any(max(bins[i:i+5]) < 3 for i in range(len(bins)-4)):
                return side
    return None


def proposal(rows, config):
    xs, ys, zs = [sorted(col) for col in zip(*rows)]
    spans = [v[-1 - len(rows) // 100] - v[len(rows) // 100] for v in (xs, ys, zs)]
    if not 400 < spans[2] < 15000 or max(spans[:2]) > 80000:
        raise ValueError("Unexpected room extent. Check units, up axis and the selected room.")
    ox, oy = (round(statistics.median(v)) for v in (xs, ys))
    oz = round(zs[len(rows) // 100])
    local = [(x - ox, y - oy, z - oz) for x, y, z in rows]
    angle = yaw(local[:12000])
    c, s = rotation(angle)
    points = [(c * x - s * y, s * x + c * y, z) for x, y, z in local]
    config.update(origin_mm=[ox, oy, oz], yaw_deg=angle)
    mid = round(statistics.median(zs) - oz)
    config["slice_mm"] = [mid - 160, mid + 160]
    z = faces(points, 2)
    if z is None:
        return "No supported floor/ceiling pair. Check the up axis and scan both surfaces."
    walls = [p for p in points if z[0] + 200 < p[2] < z[1] - 160]
    if len(walls) < 300:
        return "Insufficient wall coverage. Scan the wall faces at different heights."
    spans = [faces(walls, 0), faces(walls, 1), z]
    if not all(spans):
        return "Missing opposite walls. Isolate one room and include its corners."
    config["slice_mm"] = [z[0] + 950, z[0] + 1250]
    sections = [section(k, spans) for k in range(3)]
    for spec in sections:
        sec = cloud.Section(spec)
        for p in points:
            sec.add(p)
        try:
            proof = sec.result()
        except ValueError:
            proof = None
        if not proof or proof["pairs"] < 6 or proof["mad_mm"] > 45:
            return f"Weak support for {spec['id']}. Inspect the slice and opposing surfaces."
    weak = weak_wall(walls, spans)
    if weak:
        return (f"Long unsupported stretch on the {weak} side. Check for an opening, "
                "a return wall, glass or missing coverage. Trace the section before modeling.")
    config["sections"] = sections
    config["room"] = dict(x="X", y="Y", z="Z", wall_mm=100, slab_mm=100, openings=[])
    return (
        "Provisional rectangle. Check every side against the section. Mirrors, furniture and "
        "an adjoining room can look like walls. Check the openings listed below against your photos."
    )


def start(source, case, units, up, wanted):
    if case.exists():
        raise FileExistsError(f"Use a new folder. To revise {case}, run scripts/review.py on it.")
    suffix = source.suffix.lower()
    if suffix not in (".ply", ".xyz"):
        raise ValueError("Export a PLY point cloud or whitespace-separated XYZ.")
    if any(not kind.strip() for kind in wanted):
        raise ValueError("Give each requested detail a name")
    config = dict(units=units, up=up, requested=list(dict.fromkeys(wanted)))
    note = proposal(sample(source, config), config)
    config["proposal_note"] = note
    case.mkdir(parents=True)
    shutil.copyfile(source, case / ("scan" + suffix))
    (case / "photos").mkdir()
    for name, obj in [("survey", config), ("details", dict(title=case.name, items=[]))]:
        (case / (name + ".json")).write_text(json.dumps(obj, indent=2) + "\n", encoding="utf-8")
    print(note)
    if "room" not in config:
        print("Section only. Do not request approval for a model until geometry is ready.")
    review.prepare(case)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("source", type=Path)
    cli.add_argument("case", type=Path, help="New private folder")
    cli.add_argument("--units", required=True, choices=list(cloud.UNITS))
    cli.add_argument("--up", required=True, choices=list("xyz"))
    cli.add_argument(
        "--want", action="append", default=[], help="Repeat for each requested detail category"
    )
    args = cli.parse_args()
    try:
        start(args.source, args.case, args.units, args.up, args.want)
    except (ValueError, KeyError, IndexError, OSError) as exc:
        cli.error(str(exc))
