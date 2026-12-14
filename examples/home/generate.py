"""Fictional connected rooms. These coordinates contain no real measurements."""
import argparse
import json
from pathlib import Path
import random
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
import build
import review
import viewer


def example(folder):
    # Both rooms share one partition, with a 900 mm opening and a lintel.
    blocks = [
        ("Floor", 0, 0, -120, 6900, 3800, 0),
        ("West", -150, 0, 0, 0, 3800, 2600),
        ("East", 6900, 0, 0, 7050, 3800, 2600),
        ("EntryLeft", -150, -150, 0, 600, 0, 2600),
        ("EntryHead", 600, -150, 2100, 1500, 0, 2600),
        ("EntryRight", 1500, -150, 0, 7050, 0, 2600),
        ("NorthLeft", -150, 3800, 0, 1200, 3950, 2600),
        ("Sill", 1200, 3800, 0, 2800, 3950, 900),
        ("WindowHead", 1200, 3800, 2350, 2800, 3950, 2600),
        ("NorthRight", 2800, 3800, 0, 7050, 3950, 2600),
        ("PartitionA", 3900, 0, 0, 4000, 650, 2600),
        ("PartitionHead", 3900, 650, 2100, 4000, 1550, 2600),
        ("PartitionB", 3900, 1550, 0, 4000, 3800, 2600),
    ]
    spaces = [dict(name="Living room", rect_mm=[0, 0, 3900, 3800]),
              dict(name="Study", rect_mm=[4000, 0, 6900, 3800])]
    layout = [dict(id=name, layer="Slabs" if name == "Floor" else "Walls",
                   min=xyz[:3], max=xyz[3:], status="assumed", evidence="Fictional example")
              for name, *xyz in blocks]
    config = dict(units="mm", up="z", home=True, slice_mm=[1000, 1250], spaces=spaces, layout=layout)
    (folder / "survey.json").write_text(json.dumps(config, indent=2))
    (folder / "details.json").write_text(json.dumps(dict(title="Two rooms", synthetic=True, items=[])))
    rng = random.Random(26)
    with (folder / "scan.xyz").open("w") as stream:
        for name, x, y, z, u, v, h in blocks:
            if name == "Floor":
                points = ((a, b, 0) for a in range(x, u, 70) for b in range(y, v, 70))
            elif u - x < v - y:
                faces = (x, u) if name.startswith("Partition") else (0 if name == "West" else x,)
                points = ((a, b, c) for a in faces for b in range(y, v, 55) for c in range(z, h, 55))
            else:
                points = ((a, max(y, 0), c) for a in range(x, u, 55) for c in range(z, h, 55))
            for p in points:
                print(*(n+rng.randint(-6, 6) for n in p), file=stream)


def demo(with_3dm=False):
    # No user inputs or approval files. The example is regenerated from constants each time.
    with tempfile.TemporaryDirectory() as root:
        folder = Path(root)
        example(folder)
        data = review.inspect(folder)
        payload, solids = viewer.pack(folder, data, build.room_scene(data))
        payload["spaces"] = viewer.spaces(data["config"], payload["bounds"])
        if with_3dm:
            viewer.embed_rhino(payload, solids)
        return viewer.render(payload)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("out", type=Path)
    cli.add_argument("--with-3dm", action="store_true")
    args = cli.parse_args()
    viewer.save(args.out, demo(args.with_3dm))
