"""Start with a bare scan in an arbitrary horizontal frame."""

import json
import math
from pathlib import Path
import random
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import prepare
import build
import review
import viewer


class Intake(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.root = Path(d.name)
        self.file = self.root / "My room.XYZ"

    def scan(self, sides=6):
        rng = random.Random(23)
        a = math.radians(22.7)
        with self.file.open("w") as f:
            for i in range(12000):
                pt = [rng.random() * w for w in (4, 3, 2.45)]
                k = i % sides
                pt[k // 2] = (k % 2) * (4, 3, 2.45)[k // 2]
                x, y, z = [v + rng.gauss(0, 0.006) for v in pt]
                f.write(
                    f"{math.cos(a) * x - math.sin(a) * y + 12} {math.sin(a) * x + math.cos(a) * y - 25} {z - 1.6}\n"
                )
            f.write("100 80 -100\n")

    def test_from_scan_to_private_page(self):
        self.scan()
        case = self.root / "case"
        prepare.start(self.file, case, "m", "z", ["Socket", "Radiator"])
        data = review.inspect(case)
        self.assertIn("room", data["config"])
        spans = [data["sections"][k]["distance_mm"] for k in ("X", "Y", "Z")]
        for actual, expected in zip(sorted(spans), (2450, 3000, 4000)):
            self.assertAlmostEqual(actual, expected, delta=16)
        # Regression fixture only. A real user saves their decision from the review.
        decision = dict(
            review_id=data["review_id"], decision="approved", confirmed=True, mode="scan-only"
        )
        receipt = self.root / "decision.json"
        receipt.write_text(json.dumps(decision))
        self.assertFalse((case / "model").exists())
        build.build(case, receipt, case / "model")
        viewer.create(case, case / "room.html")
        page = (case / "room.html").read_text()
        payload = json.loads(page.split('id="payload">')[1].split("</script>")[0])
        self.assertEqual(payload["items"], [])
        self.assertEqual(payload["pending"], ["Socket", "Radiator"])
        self.assertTrue(payload["unscaled"])
        with self.assertRaises(FileExistsError):
            prepare.start(self.file, case, "m", "z", [])

    def test_missing_ceiling_stops_the_box(self):
        self.scan(5)
        case = self.root / "short"
        prepare.start(self.file, case, "m", "z", ["Window"])
        report = json.loads((case / "report.json").read_text())
        self.assertNotIn("room", report["config"])
        self.assertEqual(report["quality"]["geometry"], "section_only")
        self.assertGreater(report["quality"]["slice_cells"], 0)
        # Hits at the tops of the walls can mimic a ceiling along the perimeter.
        self.assertIn("ceiling", report["quality"]["next_action"].lower())
        for s in report["quality"]["surfaces"]:
            if s["name"] == "Ceiling":
                self.assertTrue(s["edge_only"])

    def test_reject_mesh_and_wrong_units(self):
        self.scan()
        with self.assertRaisesRegex(ValueError, "units"):
            prepare.start(self.file, self.root / "bad", "mm", "z", [])
        mesh = self.root / "mesh.ply"
        mesh.write_text(
            "ply\nformat ascii 1.0\nelement vertex 3\nproperty float x\nproperty float y\n"
            "property float z\nelement face 1\nproperty list uchar int vertex_indices\nend_header\n"
            "0 0 0\n3 0 0\n2 1 4\n3 0 1 2\n"
        )
        with self.assertRaisesRegex(ValueError, "mesh"):
            prepare.start(mesh, self.root / "no", "m", "z", [])

    def test_openings_use_approved_dimensions_and_boxes_stay_inside(self):
        frame = [5, -5, 50, 4005, 2995, 2550]
        door = dict(id="D", wall="north", at_mm=500, width_mm=900, bottom_mm=0, top_mm=2100)
        base = dict(id="D1", name="Entry", kind="Door", status="inferred", note="Door jambs")
        doc = {"items": [dict(base, opening_id="D", frame_mm=[50, 80])]}
        items, _, parts = viewer.inventory(self.root, doc, frame, frame, [door])
        self.assertEqual(items[0]["at"], [955, 2995, 1100])
        self.assertEqual(len(parts), 3)
        doc["items"] = [dict(base, wall="east", offset_mm=600, height_mm=400, size_mm=[80, 90, 25])]
        items, _, parts = viewer.inventory(self.root, doc, frame, frame)
        self.assertEqual(parts[0]["min"], [3980, 555, 405])
        self.assertEqual(parts[0]["max"], [4005, 635, 495])
        for extra in [
            dict(size_mm=[0, 5, 5]),
            dict(status="unverified"),
            dict(height_mm=20),
            dict(opening_id="D"),
            dict(parts=[]),
        ]:
            with self.assertRaises(ValueError):
                viewer.inventory(
                    self.root, {"items": [dict(doc["items"][0], **extra)]}, frame, frame, [door]
                )

    def test_partial_inventory_has_no_invented_coordinates(self):
        case = self.root / "sample"
        review.demo(case)
        data = review.inspect(case)
        data["config"]["requested"] = ["Outlet"]
        record = dict(id="P1", kind="Outlet", name="Plate", note="See photo", status="unverified",
                      photos=[{"file": "window.jpg"}])
        doc = dict(title="Inventory", items=[record], unresolved={"Outlet": 3})
        shell = build.room_scene(data)
        def pack():
            return viewer.compose(case, doc, shell, data["config"], case / "scan.ply")
        payload, result = pack()
        self.assertIsNone(payload["items"][0]["at"])
        self.assertEqual(len(payload["photos"]), 1)
        self.assertEqual(shell, result)
        record["status"] = "measured"
        with self.assertRaises(ValueError):
            pack()
        record["at_mm"] = shell["objects"][0]["max"]
        self.assertEqual(pack()[0]["pending"], ["Outlet (3 unresolved)"])
        for bad in [{"Outlet": True}, {"Door": 2}, {"Outlet": 0}]:
            doc["unresolved"] = bad
            with self.assertRaisesRegex(ValueError, "unresolved"):
                pack()

    def test_discontinuous_wall_and_unusual_up_axis(self):
        spans = [[0, 4000], [0, 3000], [0, 2450]]
        points = [[x, y, 1500] for x in range(0, 4001, 25) for y in (0, 3000)]
        points += [[x, y, 1500] for y in range(0, 3001, 25) for x in (0, 4000)]
        self.assertIsNone(prepare.weak_wall(points, spans))
        broken = [p for p in points if p[0] <= 1800 or p[1] > 100]
        self.assertEqual(prepare.weak_wall(broken, spans), "south")
        cfg = dict(units="m", up="x", room={k:k for k in "xyz"})
        note = review.axis_note(cfg, {k:dict(low_mm=0, high_mm=v) for k,v in zip("xyz", (3000,2450,4000))})
        for word in ("Up axis X", "height 4000 mm", "Unusual height"):
            self.assertIn(word, note)

    def test_comments_and_gaussian_splats(self):
        file = self.root / "scan.ply"
        header = "ply\nformat ascii 1.0\ncomment Pokój\nelement vertex 1\n"
        header += "property float x\nproperty float y\nproperty float z\n"
        file.write_text(header + "end_header\n1 2 3\n", encoding="utf-8")
        self.assertEqual(prepare.cloud.bounds(file)["count"], 1)
        file.write_text(header + "property float f_dc_0\nproperty float rot_0\n"
                        "property float scale_0\nend_header\n1 2 3 0 0 0\n", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "splat"):
            prepare.cloud.bounds(file)

    def test_plan_and_photo_require_clean_copies(self):
        case = self.root / "images"
        review.demo(case)
        review.inspect(case)
        jpg = (case / "photos" / "window.jpg").read_bytes()
        png = (case / "plan.png").read_bytes()
        (case / "plan.png").unlink()
        for sig in (b"Exif\0\0", b"http://ns.adobe.com/xap/1.0/"):
            (case / "plan.jpg").write_bytes(jpg[:3]+sig+jpg[3:])
            with self.assertRaisesRegex(ValueError, "EXIF"):
                review.inspect(case)
        with self.assertRaisesRegex(ValueError, "XMP"):
            review.image_type(png[:8]+b"iTXtXML:com.adobe.xmp"+png[8:], "sample.png")
        (case / "plan.jpg").write_bytes(b"not an image")
        with self.assertRaisesRegex(ValueError, "signature"):
            review.inspect(case)

    def test_inventory_stamp_and_changed_detail_notice(self):
        case = self.root / "case"
        review.demo(case)
        doc = json.loads((case / "details.json").read_text())
        data = review.inspect(case)
        receipt = self.root / "fixture.json"
        receipt.write_text(json.dumps(dict(review_id=data["review_id"], decision="approved",
                           confirmed=True, mode="overlay", anchors=data["config"]["anchors"],
                           inventory_id=data["inventory_id"])))
        path = case / "photos" / "window.jpg"
        original = path.read_bytes()
        path.write_bytes(original + b"!")
        self.assertNotEqual(review.inventory_id(case), data["inventory_id"])
        path.write_bytes(original)
        doc["items"][0]["note"] = "Changed observation"
        (case / "details.json").write_text(json.dumps(doc))
        build.build(case, receipt, case / "model")
        viewer.create(case, case / "changed.html")
        result = (case / "changed.html").read_text().split('id="payload">')[1].split('</script>')[0]
        self.assertTrue(json.loads(result)["changed"])

    def test_traced_layout_uses_inside_faces_and_rejects_overlap(self):
        case = self.root / "custom"
        review.demo(case)
        data = review.inspect(case)
        cfg = data["config"]
        cfg["room"]["wall_mm"] = 220
        original = build.room_scene(data)
        cfg["layout"] = original["objects"]
        with self.assertRaisesRegex(ValueError, "never both"):
            build.room_scene(data)
        del cfg["room"]
        self.assertEqual(build.room_scene(data), original)
        result, _ = viewer.compose(case, {"title": "Custom", "items": []}, original,
                                   cfg, case / "scan.ply")
        self.assertAlmostEqual(result["frame"][0] - result["bounds"][0], 220)
        cfg["layout"].append(dict(cfg["layout"][0], id="duplicate"))
        with self.assertRaisesRegex(ValueError, "Overlapping"):
            build.room_scene(data)
