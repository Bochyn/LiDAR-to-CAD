"""A local evidence sheet for agents without a browser. No inferred surfaces."""
import struct
import zlib


def sheet(rows, data):
    # The first row shows two heights. Wall views look out from inside the room.
    room = data["config"].get("room")
    if room:
        lo, hi = [[data["sections"][room[k]][end] for k in "xyz"] for end in ("low_mm", "high_mm")]
    else:
        lo, hi = [[fn(p[k] for p in rows) for k in range(3)] for fn in (min, max)]
    x, y, z = lo
    u, v, h = hi
    cuts = [(z + f*(h-z)) for f in (0.25, 0.65)]
    tile = 420
    w, height = tile*2, tile*(3 if room else 1)
    unit = max(1, u-x, v-y, h-z) / (tile-20)
    cx, cy, cz = (x+u)/2, (y+v)/2, (z+h)/2
    buf = [bytearray(b"\0" + b"\x18\x1c\x25"*w) for _ in range(height)]

    def dot(index, a, b, ink):
        col = round(tile*(index % 2 + 0.5) + a/unit)
        row = round(tile*(index // 2 + 0.5) - b/unit)
        if abs(a)/unit >= tile/2-3 or abs(b)/unit >= tile/2-3:
            return
        start = 1+3*col
        buf[row][start:start+6] = buf[row+1][start:start+6] = ink

    for p in rows:
        a, b, c = p[:3]
        ink = (bytes(map(int, p[3:])) if len(p) == 6 else b"\x91\xb4\xfc")*2
        for i, cut in enumerate(cuts):
            if abs(c-cut) <= 120:
                dot(i, a-cx, b-cy, ink)
        if room and z-50 <= c <= h+50:
            if abs(b-v) <= 400:
                dot(2, a-cx, c-cz, ink)
            if abs(a-u) <= 400:
                dot(3, cy-b, c-cz, ink)
            if abs(b-y) <= 400:
                dot(4, cx-a, c-cz, ink)
            if abs(a-x) <= 400:
                dot(5, b-cy, c-cz, ink)

    def chunk(key, value):
        return struct.pack(">I", len(value))+key+value+struct.pack(">I", zlib.crc32(key+value))

    meta = {"tile_px": tile, "mm_per_pixel": unit, "plan_center_mm": [cx, cy],
            "row_1_plan_z_mm": cuts, "plan_up": "+Y", "plan_right": "+X"}
    if room:
        meta.update(row_2=["north", "east"], row_3=["south", "west"], wall_band_mm=400)
    header = struct.pack(">2I5B", w, height, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header) +
            chunk(b"IDAT", zlib.compress(b"".join(buf), 3)) + chunk(b"IEND", b"")), meta
