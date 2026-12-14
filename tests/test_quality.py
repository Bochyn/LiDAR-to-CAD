"""Use evidence from a scan only for the questions that it can answer."""

import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import build
import quality
import review
import viewer


class Quality(unittest.TestCase):
    def setUp(self):
        root = tempfile.TemporaryDirectory()
        self.addCleanup(root.cleanup)
        self.case = Path(root.name) / "studio"

    def test_support_measures_spread_instead_of_point_count(self):
        def wall(points, gaps=()):
            return quality.surface(points, "side", 0, 0, [0, 1000], [0, 1000], gaps)

        dense = [
            (0, x + d, z + 40)
            for x in range(0, 1000, 250)
            for z in range(0, 1000, 250)
            for d in (30, 60, 90)
        ]
        self.assertEqual(wall(dense)["percent"], 100)
        patch = [p for p in dense if p[1] < 250]
        self.assertEqual(wall(patch * 100)["percent"], 25)
        self.assertEqual(wall(dense[:1] * 100)["covered"], 0)
        self.assertEqual(wall([(61, y, z) for _, y, z in dense])["covered"], 0)
        gap = wall(patch, [(250, 1000, 0, 500)])
        self.assertEqual((gap["eligible"], gap["covered"]), (10, 4))
        self.assertEqual(gap["grid"], ["1000", "1000", "1---", "1---"])
        self.assertIsNone(wall(patch, [(0, 1000, 0, 1000)])["percent"])

    def test_no_tape_no_invented_tolerance(self):
        for v in [True, -3, 0, "20", None, float("inf"), float("nan")]:
            with self.assertRaises(ValueError):
                quality.dimensions({"check_tolerance_mm": v}, None)
        self.assertEqual(quality.dimensions({}, None)["state"], "unchecked")
        readings = {
            "rows": [
                {"id": "a", "role": "fit", "delta_mm": 100},
                {"id": "b", "role": "note", "delta_mm": 60},
                {"id": "c", "role": "check", "delta_mm": -5},
            ],
            "check_mae_mm": 5,
        }
        self.assertEqual(quality.dimensions({}, readings)["state"], "compared")
        result = quality.dimensions({"check_tolerance_mm": 5}, readings)
        self.assertEqual(
            (result["state"], result["count"], result["worst_delta_mm"]),
            ("within", 1, -5),
        )

    def test_high_coverage_can_hide_a_local_error(self):
        review.demo(self.case)
        data = review.inspect(self.case)
        self.assertTrue(all(f["percent"] == 100 for f in data["quality"]["surfaces"]))
        self.assertEqual(data["quality"]["dimensions"]["state"], "compared")
        self.assertEqual(data["quality"]["dimensions"]["count"], 2)
        cfg = data["config"]
        cfg["check_tolerance_mm"] = 10
        (self.case / "survey.json").write_text(json.dumps(cfg))
        revised = review.inspect(self.case)
        self.assertNotEqual(data["review_id"], revised["review_id"])
        q = revised["quality"]
        self.assertLess(q["dimensions"]["mae_mm"], 10)
        self.assertEqual(q["dimensions"]["state"], "exceeded")
        self.assertIn("W2", q["next_action"])
        self.assertIn("-18.1 mm", q["next_action"])
        payload, _ = viewer.pack(self.case, revised, build.room_scene(revised))
        self.assertIn("±10 mm", payload["check"])

    def test_same_station_or_weak_pair_cannot_certify_a_tolerance(self):
        review.demo(self.case)
        data = review.inspect(self.case)
        cfg, sections = data["config"], data["sections"]
        cfg["check_tolerance_mm"] = 20

        def result():
            return quality.dimensions(cfg, data["scale"], sections)

        self.assertEqual(result()["state"], "within")
        station = next(spec for spec in cfg["sections"] if spec["id"] == "W2")
        original = station["patch_mm"]
        station["patch_mm"] = next(
            spec for spec in cfg["sections"] if spec["id"] == "W1"
        )["patch_mm"]
        self.assertEqual(result()["state"], "inconclusive")
        self.assertIn("reuses", result()["reasons"][0])
        station["patch_mm"] = [1800, 3000, 400, 700]
        self.assertIn("height", result()["reasons"][0])
        station["patch_mm"] = original
        sections["W2"]["pairs"] = 1
        self.assertIn("1 of 6", result()["reasons"][0])
        self.assertEqual(result()["state"], "inconclusive")
        sections["W2"].update(pairs=8, mad_mm=11)
        cfg["check_tolerance_mm"] = 10
        self.assertIn("spread", result()["reasons"][0])

    def test_shifted_door_still_conflicts_after_masking(self):
        review.demo(self.case)
        cfg = json.loads((self.case / "survey.json").read_text())
        cfg["room"]["openings"][0]["at_mm"] += 600
        (self.case / "survey.json").write_text(json.dumps(cfg))
        q = review.inspect(self.case)["quality"]
        self.assertEqual(q["geometry"], "inspect")
        self.assertTrue(any("Door-01" in line for line in q["flags"]))

    def test_partial_coverage_full_and_missing_categories(self):
        doc = {
            "items": [
                {"kind": "Outlet", "status": "measured", "at_mm": [0, 15, 20]},
                {"kind": "Outlet", "status": "inferred", "photos": [{"file": "p.jpg"}]},
                {"kind": "Outlet", "status": "unverified"},
            ],
            "unresolved": {"Outlet": 3},
        }
        outlet, door = quality.detail_counts(["Outlet", "Door"], doc)
        self.assertEqual(
            (outlet["measured"], outlet["inferred"], outlet["with_photo"]), (1, 0, 1)
        )
        self.assertEqual(outlet["unresolved"], 3)
        self.assertEqual(door["records"], 0)

    def test_layout_uses_supported_side_and_top_of_slab(self):
        rows = [(100, y, z) for y in range(0, 1000, 40) for z in range(0, 1000, 40)]
        data = {
            "config": {
                "layout": [
                    {
                        "id": "W",
                        "min": [0, 0, 0],
                        "max": [100, 1000, 1000],
                        "layer": "Walls",
                    },
                    {
                        "id": "S",
                        "min": [0, 0, -80],
                        "max": [1000, 1000, 0],
                        "layer": "Slabs",
                    },
                ]
            },
            "points": [[100, 0], [100, 200]],
            "scale": None,
            "sections": {},
        }
        q = quality.assess(rows * 3, data, {})
        self.assertEqual([f["offset_mm"] for f in q["surfaces"]], [100, 0])
        self.assertEqual(q["surfaces"][0]["percent"], 100)
        self.assertEqual(q["scope"], "layout")
        self.assertEqual(q["geometry"], "inspect")
        self.assertTrue(any("duplicate" in f for f in q["flags"]))
        self.assertIn("S has", q["next_action"])
