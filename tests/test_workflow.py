"""Synthetic fixtures only. No CAD installation or network needed."""
import copy
import io
import itertools
import json
import struct
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import build
import cloud
import review
from check_scale import compare


class Workflow(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.case = Path(tmp.name) / "case"
        review.demo(cls.case)
        cls.data = review.inspect(cls.case)
        cls.receipt = {"review_id": cls.data["review_id"], "mode": "overlay",
                       "decision": "approved", "confirmed": True,
                       "anchors": cls.data["config"]["anchors"]}

    def test_synthetic_sections_and_holdout(self):
        sections = self.data["sections"]
        self.assertAlmostEqual(sections["W1"]["distance_mm"], 4800, delta=2)
        self.assertAlmostEqual(sections["W2"]["distance_mm"], 4782, delta=2)
        self.assertAlmostEqual(sections["H1"]["distance_mm"], 2600, delta=2)
        self.assertEqual(self.data["scale"]["check_count"], 2)

    def test_registration_direction_and_check_exclusion(self):
        a = copy.deepcopy(self.receipt["anchors"])
        matrix = build.alignment(a, 35)["plan_px_to_scan_mm"]
        for pair in a[:2]:
            u, v = pair["plan_px"]
            for row, expected in zip(matrix, pair["scan_mm"]):
                self.assertAlmostEqual(row[0]*u + row[1]*v + row[2], expected)
        a[2]["scan_mm"][1] -= 200
        self.assertEqual(matrix, build.alignment(a, None)["plan_px_to_scan_mm"])
        with self.assertRaisesRegex(ValueError, "max_error"):
            build.alignment(a, 35)

    def test_room_comparison_follows_selected_faces(self):
        proof = build.verify(self.data, self.receipt)
        self.assertIn("wall_checks", proof)
        self.assertEqual([w["state"] for w in proof["wall_checks"]], ["compared"] * 4)
        station = proof["room_checks"][0]
        self.assertEqual((station["source"], station["id"]), ("W1", "W2"))
        floor = build.room_scene(self.data)["objects"][0]
        self.assertEqual(station["model_mm"], floor["max"][0] - floor["min"][0])
        self.assertAlmostEqual(station["model_minus_scan_mm"], 18, delta=2)
        self.assertAlmostEqual(station["model_minus_tape_mm"], 0, delta=2)
        for bad in [["W1"], ["unknown"], ["W2", "W2"]]:
            room = {**self.data["config"]["room"], "checks": bad}
            with self.assertRaisesRegex(ValueError, "check"):
                review.room_checks(room, self.data["sections"], None)

    def test_malformed_pairs_and_duplicate_input_keys(self):
        pair = self.receipt["anchors"][0]
        for pairs in [[pair, pair], [None], [{**pair, "scan_mm": [True, 1]}], {"x": 1}]:
            with self.assertRaises(ValueError):
                review.validate_anchors(pairs)
        with tempfile.TemporaryDirectory() as root:
            case = Path(root)
            (case / "survey.json").write_text('{"units":"m","units":"cm"}')
            (case / "scan.xyz").touch()
            with self.assertRaisesRegex(ValueError, "duplicate JSON key"):
                review.inspect(case)

    def test_reflection_and_missing_check(self):
        a = copy.deepcopy(self.receipt["anchors"])
        for p in a:
            p["plan_px"][0] *= -1
        for invalid in [a, a[:2], a[:1], []]:
            with self.assertRaises(ValueError):
                build.alignment(invalid, None)

    def test_revision_and_unconfirmed_decisions_block(self):
        for field, value in [("decision", "revise"), ("confirmed", False),
                             ("confirmed", "yes"), ("mode", "scan-only"), ("review_id", "stale")]:
            with self.assertRaises(ValueError):
                build.verify(self.data, {**self.receipt, field: value})

    def test_stale_input_blocks_build_without_files(self):
        with tempfile.TemporaryDirectory() as root:
            case = Path(root) / "demo"
            review.demo(case)
            csv = case / "measurements.csv"
            csv.write_text(csv.read_text().replace("4801", "4809"))
            approval = case / "approval.json"
            approval.write_text(json.dumps(self.receipt))
            with self.assertRaisesRegex(ValueError, "does not match"):
                build.build(case, approval, case / "out")
            self.assertFalse((case / "out").exists())

    def test_model_has_openings_and_separate_nonoverlapping_boxes(self):
        verified = build.verify(self.data, self.receipt)
        self.assertEqual(verified["scale_applied"], 1)
        scene = build.room_scene(self.data)
        self.assertEqual(len(scene["objects"]), 10)
        for a, b in itertools.combinations(scene["objects"], 2):
            self.assertTrue(any(x <= y or z <= w for x, y, z, w in
                                zip(a["max"], b["min"], b["max"], a["min"])))

        def solid(point):
            return any(all(lo < p < hi for lo, p, hi in zip(o["min"], point, o["max"]))
                       for o in scene["objects"])

        self.assertFalse(solid((1000, -50, 900)))  # door
        self.assertTrue(solid((1000, -50, 2300)))
        self.assertFalse(solid((3200, 3470, 1500)))  # window
        self.assertTrue(solid((3200, 3470, 500)))
        self.assertTrue(solid((3200, 3470, 2400)))

    def test_overlapping_openings(self):
        cfg = copy.deepcopy(self.data["config"])
        ops = cfg["room"]["openings"]
        ops.append({**ops[0], "id": "second"})
        with self.assertRaisesRegex(ValueError, "overlapping"):
            build.room_scene({**self.data, "config": cfg})

    def test_scan_only(self):
        with tempfile.TemporaryDirectory() as root:
            case = Path(root)
            (case / "survey.json").write_text('{"units":"cm","up":"y","slice_mm":[900,1100]}')
            scan = case / "scan.xyz"
            scan.write_text("# cm\n0 100 0\n20 100 0\n20 100 -30\n0 100 -30\n")
            raw = review.inspect(case)
            self.assertEqual(raw["points"][-1], [0, 300])
            self.assertIsNone(raw["scale"])
            proof = {**self.receipt, "mode": "scan-only", "review_id": raw["review_id"], "anchors": []}
            self.assertNotIn("alignment", build.verify(raw, proof))
            with self.assertRaises(ValueError):
                cloud.survey(scan, {"units": "m", "up": "y", "slice_mm": [900, 1100]})

    def test_scale_does_not_fit_control_or_notes(self):
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / "sample.csv"
            path.write_text("id,role,tape_mm,scan_mm\na,fit,1000,500\nb,check,800,400\nc,note,200,600\n")
            result = compare(path)
            self.assertEqual(result["candidate"], 2)
            self.assertEqual(result["check_mae_mm"], 400)
            self.assertEqual(result["candidate_check_mae_mm"], 0)
            for bad in ["a,check,1,1", "b,fit,nan,1", "b,fit,1,0"]:
                path.write_text("id,role,tape_mm,scan_mm\na,fit,5,5\n"+bad+"\n")
                with self.assertRaises(ValueError):
                    compare(path)

    def test_ply_endian_property_order_and_truncation(self):
        for order, tag in [("<", "little"), (">", "big")]:
            header = (f"ply\nformat binary_{tag}_endian 1.0\nelement vertex 1\nproperty uchar red\n"
                      "property float z\nproperty double x\nproperty short y\nend_header\n").encode()
            data = header + struct.pack(order+"Bfdh", 255, 3.5, 1, 2)
            self.assertEqual(list(cloud.ply(io.BytesIO(data))), [(1, 2, 3.5)])
            with self.assertRaises(ValueError):
                list(cloud.ply(io.BytesIO(data[:-1])))

    def test_modelar_binary_y_and_z_exports_match_including_color(self):
        header = (b"ply\nformat binary_little_endian 1.0\nelement vertex 2\n"
                  b"property float x\nproperty float y\nproperty float z\n"
                  b"property uchar red\nproperty uchar green\nproperty uchar blue\n"
                  b"property int block\nend_header\n")
        with tempfile.TemporaryDirectory() as root:
            for up, xyz in [("y", (1.25, 2.5, -0.75)), ("z", (1.25, 0.75, 2.5))]:
                path = Path(root) / (up + ".ply")
                path.write_bytes(header + struct.pack("<3f3Bi", *xyz, 12, 23, 34, 5)
                                 + struct.pack("<3f3Bi", -1, 0, 0, 45, 56, 67, 11))
                rows = list(cloud.points(path, {"units": "m", "up": up}, color=True))
                self.assertEqual(rows, [(1250, 750, 2500, 12, 23, 34), (-1000, 0, 0, 45, 56, 67)])

    def test_unsupported_patch_is_not_a_zero_width(self):
        section = cloud.Section(self.data["config"]["sections"][0])
        with self.assertRaisesRegex(ValueError, "no supported"):
            section.result()


if __name__ == "__main__":
    unittest.main()
