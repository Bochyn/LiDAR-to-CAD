"""Deterministic, fictional one-room capture. Design coordinates below are mm."""
import random
from pathlib import Path


def generate(path):
    rng = random.Random(37)
    data = []

    def add(x, y, z):
        data.append(" ".join(f"{(c + rng.gauss(0, 3))/1000:.6f}" for c in (x, y, z)))

    for z in range(20, 2600, 40):
        for y in range(20, 3400, 40):
            add(0, y, z)
            # A local discrepancy. Scaling the whole room to it would be misleading.
            add(4782 if y > 1800 else 4800, y, z)
        for x in range(20, 4800, 40):
            if not (600 < x < 1500 and z < 2100):
                add(x, 0, z)
            if not (2400 < x < 4000 and 920 < z < 2200):
                add(x, 3400, z)
    for x in range(20, 4800, 40):
        for y in range(20, 3400, 40):
            add(x, y, 0)
            add(x, y, 2600)
    for x in range(2700, 3900, 40):
        for y in range(2650, 3250, 40):
            add(x, y, 740)  # Desk below the cut.
    with Path(path).open("x", encoding="ascii", newline="\n") as f:
        f.write("ply\nformat ascii 1.0\ncomment synthetic room in metres\n")
        f.write(f"element vertex {len(data)}\nproperty float x\nproperty float y\nproperty float z\nend_header\n")
        f.write("\n".join(data) + "\n")
