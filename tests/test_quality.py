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

    def test_wall_limit_is_independent_of_tape_checks(self):
        review.demo(self.case)
        original = review.inspect(self.case)
        cfg = original["config"]
        cfg.update(wall_tolerance_mm=10, check_tolerance_mm=20)
        (self.case / "survey.json").write_text(json.dumps(cfg))
        revised = review.inspect(self.case)
        q = revised["quality"]
        self.assertEqual(q["dimensions"]["state"], "within")
        self.assertEqual(q["geometry"], "inspect")
        self.assertIn("East", q["next_action"])
        self.assertNotEqual(original["review_id"], revised["review_id"])
        east = next(f for f in q["surfaces"] if f["name"] == "East")
        self.assertEqual(east["percent"], 100)
        fit = east["wall_fit"]
        self.assertEqual(fit["state"], "exceeded")
        self.assertEqual((fit.get("over_limit"), fit["measured"]), (77, 154))
        self.assertGreater(fit["worst_u_mm"][0], 1800)
        self.assertAlmostEqual(fit["worst_mm"], 18, delta=3)
        payload, _ = viewer.pack(self.case, revised, build.room_scene(revised))
        self.assertIn("East", payload["check"])
        self.assertEqual(
            review.iteration(self.case, revised, None, None)["wall"], "East"
        )

    def test_packaged_wall_example_matches_the_documented_limit(self):
        root = Path(__file__).resolve().parents[1]
        page = (root / "docs/review.html").read_text(encoding="utf-8")
        payload = page.split('<script type="application/json" id="data">', 1)[1]
        demo = json.loads(payload.split("</script>", 1)[0])
        east = next(f for f in demo["quality"]["surfaces"] if f["name"] == "East")
        fit = east["wall_fit"]
        self.assertEqual((fit["tolerance_mm"], fit["state"]), (10, "exceeded"))
        self.assertEqual((fit["over_limit"], fit["measured"]), (77, 154))
        self.assertEqual(round(fit["worst_mm"], 1), 19.8)
        default = json.loads((root / "examples/room/survey.json").read_text())
        self.assertNotIn("wall_tolerance_mm", default)

    def test_return_and_opening_points_cannot_validate_wall_fit(self):
        # A partial opening misses the cell centre. The floor can also light up this cell.
        rows = [(0, x, z) for x in (80, 110, 150) for z in (5, 75, 100)]
        face = quality.surface(
            rows,
            "side",
            0,
            0,
            [0, 250],
            [0, 250],
            [(0, 250, 0, 120)],
            wall=True,
            limit=10,
        )
        self.assertEqual(face["percent"], 100)
        self.assertEqual(face["wall_fit"]["state"], "inconclusive")
        self.assertIsNone(face["deviations_mm"][0][0])

    def test_layout_corners_do_not_change_the_room_verdict(self):
        review.demo(self.case)
        data = review.inspect(self.case)
        for thickness in (140, 220, 300):
            with self.subTest(thickness=thickness):
                data["config"]["room"]["wall_mm"] = thickness
                cfg = dict(data["config"], wall_tolerance_mm=10)
                cfg["layout"] = build.room_scene(data)["objects"]
                del cfg["room"]
                (self.case / "survey.json").write_text(json.dumps(cfg))
                q = review.inspect(self.case)["quality"]
                issues = quality.wall_issues(q["surfaces"])
                self.assertEqual([w["name"] for w in issues], ["east-end"])
                self.assertAlmostEqual(issues[0]["worst_mm"], 19.8, delta=0.1)

    def test_layout_excludes_the_join_and_return_of_a_partition(self):
        layout = [
            {
                "id": "Long",
                "layer": "Walls",
                "min": [0, -200, 0],
                "max": [1250, 0, 1000],
            },
            {"id": "T", "layer": "Walls", "min": [500, 0, 0], "max": [750, 900, 1000]},
        ]
        rows = [
            (x, 0, z)
            for x in range(0, 1250, 40)
            if not 500 <= x <= 750
            for z in range(0, 1000, 40)
        ]
        rows.extend((x, 45, z) for x in (499, 751) for z in range(1000))
        data = {"config": {"layout": layout, "wall_tolerance_mm": 10}}
        face = next(quality.surfaces(rows, data))
        self.assertEqual(face["grid"], ["11-11"] * 4)
        self.assertEqual(face["wall_fit"]["state"], "within")
        self.assertEqual(face["wall_fit"]["worst_mm"], 0)

    def test_thin_lining_uses_the_side_facing_the_points(self):
        wall = {
            "id": "Lining",
            "layer": "Walls",
            "min": [0, 0, 0],
            "max": [50, 2000, 2500],
        }
        data = {"config": {"layout": [wall], "wall_tolerance_mm": 10}}
        rows = [(50, y, z) for y in range(0, 2000, 40) for z in range(0, 2500, 40)]
        fit = next(quality.surfaces(rows, data))["wall_fit"]
        self.assertEqual((fit["offset_mm"], fit["state"]), (50, "within"))
        self.assertFalse(fit["other_side_assessed"])

    def test_long_wall_checks_the_last_patch_even_when_p95_is_small(self):
        # Repeated hits in one square must not hide a local step.
        wall = {
            "id": "W",
            "layer": "Walls",
            "min": [0, 0, 0],
            "max": [10000, 120, 1000],
        }
        data = {
            "config": {"layout": [wall]},
            "scale": None,
            "sections": {},
            "points": [],
        }
        rows = [
            (x + d, 2, z + h)
            for x in range(0, 10000, 250)
            for z in range(0, 1000, 250)
            for d in (90, 120, 150)
            for h in (100, 150)
        ]
        rows[-6:] = [(x, -12, z) for x, _, z in rows[-6:]]
        rows.extend([(9870, 0, 850)] * 100)

        def check(limit):
            data["config"]["wall_tolerance_mm"] = limit
            q = quality.assess(rows, data, {})
            self.assertIn("wall_fit", q["surfaces"][0])
            return q["surfaces"][0]["wall_fit"]

        fit = check(12)
        self.assertEqual(
            (fit["state"], fit["p95_mm"], fit["worst_mm"]), ("within", 2, 12)
        )
        self.assertEqual(fit["worst_u_mm"], [9750, 10000])
        self.assertEqual(fit["worst_v_mm"], [750, 1000])
        self.assertEqual(fit.get("min_squares"), 6)
        self.assertEqual(check(11.999)["state"], "exceeded")
        rows[:] = [p for p in rows if p[0] < 9750]
        rows.extend((x, 0, 5) for x in range(9800, 9990, 25))
        rows.extend(
            (x, -61, z) for x in range(9800, 9990, 25) for z in range(0, 1000, 40)
        )
        self.assertEqual(check(12)["state"], "inconclusive")
        rows.clear()
        self.assertIsNone(check(12)["worst_mm"])
        for invalid in [True, "5", None, 0, -1, 60, 90, float("nan"), float("inf")]:
            with self.assertRaises(ValueError):
                check(invalid)

    def test_a_line_of_hits_can_cover_a_cell_but_cannot_verify_the_patch(self):
        for line in (
            [(x, 90) for x in (80, 110, 150)],
            [(x, x) for x in (65, 95, 130, 170)],
        ):
            rows = [(0, x, y) for x, y in line] + [(70, x, y) for x, y in line]
            for limit in (None, 10):
                f = quality.surface(
                    rows, "side", 0, 0, [0, 250], [0, 250], wall=True, limit=limit
                )
                self.assertEqual(f["percent"], 100)
                self.assertEqual(f["wall_fit"]["state"], "inconclusive")
                self.assertEqual(quality.wall_issues([f]), [f["wall_fit"]])

    def test_narrow_pier_needs_a_section_even_with_dense_returns(self):
        for width in (100, 120):
            rows = [(0, x, y) for x in range(0, width, 5) for y in range(0, 1000, 20)]
            f = quality.surface(
                rows, "pier", 0, 0, [0, width], [0, 1000], wall=True, limit=10
            )
            self.assertEqual(f["percent"], 100)
            fit = f["wall_fit"]
            self.assertEqual(fit["eligible"], 0)
            self.assertEqual(fit["state"], "not_assessable")
            self.assertIsNone(fit["worst_mm"])

    def test_a_missing_patch_warns_without_a_tolerance(self):
        rows = [(0, x, y) for x in range(80, 750, 30) for y in range(80, 940, 30)]
        f = quality.surface(rows, "side", 0, 0, [0, 1000], [0, 1000], wall=True)
        self.assertEqual(f["wall_fit"]["state"], "inconclusive")
        self.assertEqual(quality.wall_issues([f]), [f["wall_fit"]])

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
