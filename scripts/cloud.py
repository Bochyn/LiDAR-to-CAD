"""Read local metric point data, take a plan slice and measure opposing faces."""
import math
import random
import statistics
import struct
from collections import defaultdict

from check_scale import positive

TYPES = dict(zip("char uchar short ushort int uint float double".split(), "bBhHiIfd"))
TYPES.update(zip("int8 uint8 int16 uint16 int32 uint32 float32 float64".split(), "bBhHiIfd"))
UNITS = {"mm": 1, "cm": 10, "m": 1000, "in": 25.4, "ft": 304.8}


def ply(stream, color=False):
    if stream.readline(16).strip() != b"ply":
        raise ValueError("Missing PLY signature")
    fmt, count, element = None, None, None
    props = {}
    for _ in range(4096):
        parts = stream.readline(8192).decode("utf-8", errors="replace").split()
        if not parts:
            raise ValueError("Incomplete PLY header")
        if parts[0] == "end_header":
            break
        if parts[0] == "format":
            fmt = parts[1]
        elif parts[0] == "element":
            element = parts[1]
            if element == "face" and int(parts[2]) > 0:
                raise ValueError("This PLY is a mesh. Export a point cloud or convert a copy and document the sampling.")
            if count is None:
                if element != "vertex":
                    raise ValueError("Export a vertex-first PLY")
                count = int(parts[2])
            elif element == "vertex":
                raise ValueError("Multiple vertex blocks")
        elif parts[0] == "property" and element == "vertex":
            if len(parts) != 3 or parts[1] not in TYPES or parts[2] in props:
                raise ValueError("Expected distinct scalar vertex properties")
            props[parts[2]] = TYPES[parts[1]]
    else:
        raise ValueError("Oversized PLY header")
    if not count or count < 0 or not {"x", "y", "z"} <= props.keys():
        raise ValueError("Expected vertices with x, y, z")
    if any(k.startswith(("f_dc_", "f_rest_")) for k in props) or {"rot_0", "scale_0"} <= props.keys():
        raise ValueError("This PLY looks like a Gaussian splat. Export a measured point cloud.")
    xyz = [list(props).index(k) for k in "xyz"]
    channels = ("red", "green", "blue")
    if color and all(props.get(k) == "B" for k in channels):
        xyz.extend(list(props).index(k) for k in channels)
    if fmt == "ascii":
        for _ in range(count):
            values = stream.readline().split()
            if len(values) != len(props):
                raise ValueError("Truncated or inconsistent PLY vertex")
            yield tuple(float(values[i]) for i in xyz)
    elif fmt in ("binary_little_endian", "binary_big_endian"):
        record = struct.Struct(("<" if fmt == "binary_little_endian" else ">") + "".join(props.values()))
        for _ in range(count):
            buf = stream.read(record.size)
            if len(buf) != record.size:
                raise ValueError("Truncated PLY body")
            fields = record.unpack(buf)
            yield tuple(fields[i] for i in xyz)
    else:
        raise ValueError("Unsupported PLY encoding")


def xyz(stream):
    for line in stream:
        line = line.strip()
        if line and not line.startswith(b"#"):
            fields = line.split()
            if len(fields) < 3:
                raise ValueError("Use one whitespace-separated X Y Z triplet per line")
            yield tuple(map(float, fields[:3]))


def finite(values, n):
    if not isinstance(values, (list, tuple)) or len(values) != n or not all(
            type(v) in (float, int) and math.isfinite(v) for v in values):
        raise ValueError(f"Expected {n} finite numbers")
    return values


def points(path, config, color=False):
    unit, up = config.get("units"), config.get("up")
    if unit not in UNITS or up not in ("x", "y", "z"):
        raise ValueError("Set survey.json units (mm, cm, m, in, ft) and up (x, y, z) explicitly")
    mul = UNITS[unit]
    ox, oy, oz = finite(config.get("origin_mm", [0, 0, 0]), 3)
    angle = math.radians(finite([config.get("yaw_deg", 0)], 1)[0])
    c, s = math.cos(angle), math.sin(angle)
    with path.open("rb") as stream:
        samples = ply(stream, color=color) if path.suffix.lower() == ".ply" else xyz(stream)
        for sample in samples:
            x, y, z = sample[:3]
            if not (math.isfinite(x) and math.isfinite(y) and math.isfinite(z)):
                raise ValueError("Scan contains non-finite coordinates")
            if up == "y":
                y, z = -z, y
            elif up == "x":
                x, y, z = y, z, x
            x, y, z = x*mul - ox, y*mul - oy, z*mul - oz
            yield (c*x - s*y, s*x + c*y, z) + sample[3:]


class Section:
    """Compare medians of spatially matched patches, one vote per supported pair."""
    def __init__(self, spec):
        self.key = spec["id"]
        if not isinstance(self.key, str) or not self.key.strip():
            raise ValueError("Section IDs must be non-empty strings")
        self.axis = ("x", "y", "z").index(spec["axis"])
        self.u, self.v = [i for i in range(3) if i != self.axis]
        self.a, self.b, self.c, self.d = finite(spec["faces_mm"], 4)
        self.u0, self.u1, self.v0, self.v1 = finite(spec["patch_mm"], 4)
        if not (self.a < self.b <= self.c < self.d and self.u0 < self.u1 and self.v0 < self.v1):
            raise ValueError(f"{self.key}: invalid face bands or patch")
        self.cell = positive(spec.get("cell_mm", 200), self.key)
        self.minimum = spec.get("min_points", 4)
        if type(self.minimum) is not int or self.minimum < 1:
            raise ValueError("min_points must be a positive integer")
        self.grid = defaultdict(lambda: ([], []))

    def add(self, p):
        w = p[self.axis]
        if self.a <= w < self.b or self.c <= w < self.d:
            u, v = p[self.u], p[self.v]
            if self.u0 <= u < self.u1 and self.v0 <= v < self.v1:
                key = (int((u-self.u0)/self.cell), int((v-self.v0)/self.cell))
                self.grid[key][w >= self.c].append(w)

    def result(self):
        pairs = [(statistics.median(l), statistics.median(r)) for l, r in self.grid.values()
                 if min(len(l), len(r)) >= self.minimum]
        if not pairs:
            raise ValueError(f"{self.key}: no supported opposing patches. Inspect face bands and density.")
        lengths = [r-l for l, r in pairs]
        mid = statistics.median(lengths)
        return {"axis": "xyz"[self.axis], "pairs": len(pairs), "distance_mm": mid,
                "mad_mm": statistics.median(abs(x-mid) for x in lengths),
                "low_mm": statistics.median(l for l, _ in pairs),
                "high_mm": statistics.median(r for _, r in pairs)}


class Sample:
    """Fixed-seed reservoir to avoid taking just the beginning of a scan."""

    def __init__(self, limit=50000):
        self.rows = []
        self.limit = limit
        self.rng = random.Random(13)
        self.count = 0

    def add(self, point):
        self.count += 1
        if self.count <= self.limit:
            self.rows.append(point)
        else:
            index = self.rng.randrange(self.count)
            if index < self.limit:
                self.rows[index] = point


def survey(path, config, limit=45000, sample=None, volume=None):
    z0, z1 = finite(config["slice_mm"], 2)
    if z0 >= z1:
        raise ValueError("slice_mm needs increasing lower and upper heights")
    sections = [Section(spec) for spec in config.get("sections", [])]
    if len({s.key for s in sections}) != len(sections):
        raise ValueError("Each section must have a unique ID")
    rng = random.Random(42)
    preview, n, included = [], 0, 0
    for row in points(path, config, color=volume is not None):
        if volume is not None:
            volume.add(row)
        p = row[:3]
        n += 1
        if sample is not None:
            sample.add(p)
        for sec in sections:
            sec.add(p)
        if z0 <= p[2] < z1:
            included += 1
            j = included-1 if included <= limit else rng.randrange(included)
            xy = [round(p[0], 2), round(p[1], 2)]
            if j == len(preview):
                preview.append(xy)
            elif j < limit:
                preview[j] = xy
    if len(preview) < 3 or any(max(a) == min(a) for a in zip(*preview)):
        raise ValueError(f"Unusable horizontal slice ({included}/{n} points). Check units, up, origin and slice_mm.")
    return {"count": n, "in_slice": included, "points": preview,
            "sections": {s.key: s.result() for s in sections}}


def bounds(path):
    if path.suffix.lower() not in (".ply", ".xyz"):
        raise ValueError("Expected .ply or .xyz")
    low, high, n = [math.inf]*3, [-math.inf]*3, 0
    with path.open("rb") as stream:
        for pt in (ply if path.suffix.lower() == ".ply" else xyz)(stream):
            n += 1
            for i, value in enumerate(pt):
                if not math.isfinite(value):
                    raise ValueError("Non-finite coordinate")
                low[i] = min(low[i], value)
                high[i] = max(high[i], value)
    if not n:
        raise ValueError("Empty scan")
    return {"count": n, "min": low, "max": high, "span": [b-a for a, b in zip(low, high)]}


if __name__ == "__main__":
    import argparse
    import json
    from pathlib import Path
    p = argparse.ArgumentParser(description="Inspect source bounds in raw file units before choosing a transform.")
    p.add_argument("file", type=Path)
    try:
        print(json.dumps(bounds(p.parse_args().file), indent=2, allow_nan=False))
    except (OSError, ValueError, IndexError) as exc:
        p.error(str(exc))
