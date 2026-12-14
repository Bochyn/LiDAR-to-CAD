"""Tests for the shared scene validation and safe publishing (stdlib only).

Run from the repository root:
    python3 -m unittest discover -s tests
"""

import copy
import importlib.util
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import scene as sc  # noqa: E402

VALID = {
    "schema": 1,
    "units": "mm",
    "review_id": "review-1",
    "objects": [
        {"id": "Wall-01", "layer": "Walls", "status": "measured", "evidence": "tape",
         "min": [0, 0, 0], "max": [3000, 100, 2700]},
        {"id": "Slab-01", "layer": "Slabs", "status": "assumed", "evidence": "typical",
         "min": [-10.5, -10, -200], "max": [3000, 4000, 0]},
        {"id": "Wall-02", "layer": "Walls", "status": "inferred", "evidence": "plan",
         "min": [0, 100, 0], "max": [100, 4000, 2700]},
    ],
}


def scene_with(**changes):
    """A copy of VALID with top-level or first-object fields replaced."""
    data = copy.deepcopy(VALID)
    for key, value in changes.items():
        target = data if key in data else data["objects"][0]
        if value is ...:
            del target[key]
        else:
            target[key] = value
    return data


class ValidSceneTests(unittest.TestCase):
    @unittest.skipUnless(importlib.util.find_spec("rhino3dm"), "optional rhino3dm")
    def test_rhino_round_trip(self):
        import export_rhino

        with tempfile.TemporaryDirectory() as root:
            spec = Path(root) / "scene.json"
            spec.write_text(json.dumps(VALID))
            out = Path(root) / "room.3dm"
            export_rhino.export(spec, out)
            export_rhino.check_model(str(out), sc.validate_scene(VALID))

    def test_valid_scene_is_parsed(self):
        scene = sc.validate_scene(VALID)
        self.assertEqual(scene.review_id, "review-1")
        self.assertEqual([b.id for b in scene.objects], ["Wall-01", "Slab-01", "Wall-02"])
        self.assertEqual(scene.layers, ("Walls", "Slabs"))
        wall = scene.objects[0]
        self.assertEqual(wall.min, (0.0, 0.0, 0.0))
        self.assertEqual(wall.size, (3000.0, 100.0, 2700.0))
        self.assertEqual(wall.center, (1500.0, 50.0, 1350.0))

    def test_extra_fields_are_ignored(self):
        data = scene_with(note="anything")
        data["objects"][0]["confidence"] = 0.9
        self.assertEqual(len(sc.validate_scene(data).objects), 3)

    def test_unicode_names_are_allowed(self):
        self.assertEqual(sc.validate_scene(scene_with(layer="Ściany 1.a")).layers[0], "Ściany 1.a")

    def test_provenance_includes_review_id(self):
        scene = sc.validate_scene(VALID)
        attrs = sc.provenance(scene, scene.objects[1])
        self.assertEqual(attrs["lidar_to_cad.review_id"], "review-1")
        self.assertEqual(attrs["lidar_to_cad.status"], "assumed")
        self.assertEqual(attrs["lidar_to_cad.id"], "Slab-01")


class InvalidSceneTests(unittest.TestCase):
    def assertRejected(self, data, fragment):
        with self.assertRaises(sc.SceneError) as ctx:
            sc.validate_scene(data)
        self.assertIn(fragment, str(ctx.exception))

    def test_top_level(self):
        self.assertRejected([], "JSON object")
        self.assertRejected(scene_with(schema=2), "schema")
        self.assertRejected(scene_with(schema=True), "schema")
        self.assertRejected(scene_with(units="m"), "units")
        self.assertRejected(scene_with(review_id="  "), "review_id")
        self.assertRejected(scene_with(review_id=...), "review_id")
        self.assertRejected(scene_with(objects=[]), "non-empty list")

    def test_status(self):
        self.assertRejected(scene_with(status="guessed"), "status")
        self.assertRejected(scene_with(status=...), "status")

    def test_evidence(self):
        self.assertRejected(scene_with(evidence=""), "evidence")
        self.assertRejected(scene_with(evidence="x" * 1001), "evidence")
        self.assertRejected(scene_with(evidence="a\x00b"), "control")

    def test_names(self):
        self.assertRejected(scene_with(id=""), "id")
        self.assertRejected(scene_with(id=7), "id")
        self.assertRejected(scene_with(id=" Wall"), "start with")
        self.assertRejected(scene_with(id="Wall "), "start with")
        self.assertRejected(scene_with(layer="Walls::Inner"), "may contain only")
        self.assertRejected(scene_with(id="W" * 64), "63")

    def test_duplicate_ids_including_case(self):
        data = scene_with()
        data["objects"][1]["id"] = "Wall-01"
        self.assertRejected(data, "duplicate object id")
        data["objects"][1]["id"] = "WALL-01"
        self.assertRejected(data, "duplicate object id")

    def test_layer_names_differing_only_by_case(self):
        data = scene_with()
        data["objects"][2]["layer"] = "walls"
        self.assertRejected(data, "differ only by case")

    def test_coordinates(self):
        self.assertRejected(scene_with(min=[0, 0]), "3 numbers")
        self.assertRejected(scene_with(min=(0, 0, 0)), "3 numbers")
        self.assertRejected(scene_with(min=[0, "0", 0]), "only numbers")
        self.assertRejected(scene_with(min=[0, True, 0]), "only numbers")
        self.assertRejected(scene_with(min=[0, float("nan"), 0]), "finite")
        self.assertRejected(scene_with(max=[float("inf"), 100, 2700]), "finite")
        self.assertRejected(scene_with(max=[10**400, 100, 2700]), "finite")
        self.assertRejected(scene_with(max=[2_000_000, 100, 2700]), "within")

    def test_min_must_be_below_max(self):
        self.assertRejected(scene_with(max=[3000, 0, 2700]), "max.y")
        self.assertRejected(scene_with(min=[0, 0, 2800]), "max.z")
        self.assertRejected(scene_with(max=[0.05, 100, 2700]), "max.x")


class LoadSceneTests(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.path = Path(self.dir.name) / "scene.json"

    def tearDown(self):
        self.dir.cleanup()

    def load_text(self, text):
        self.path.write_text(text, encoding="utf-8")
        return sc.load_scene(self.path)

    def test_loads_file(self):
        self.assertEqual(len(self.load_text(json.dumps(VALID)).objects), 3)

    def test_rejects_nan_literal(self):
        text = json.dumps(VALID).replace("2700]", "NaN]", 1)
        with self.assertRaisesRegex(sc.SceneError, "NaN"):
            self.load_text(text)

    def test_rejects_duplicate_keys(self):
        text = json.dumps(VALID).replace('"units": "mm"', '"units": "mm", "units": "mm"')
        with self.assertRaisesRegex(sc.SceneError, "duplicate JSON key"):
            self.load_text(text)

    def test_rejects_invalid_json_and_missing_file(self):
        with self.assertRaisesRegex(sc.SceneError, "invalid JSON"):
            self.load_text("{")
        with self.assertRaisesRegex(sc.SceneError, "cannot read"):
            sc.load_scene(Path(self.dir.name) / "missing.json")


class PublishTests(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.root = Path(self.dir.name)

    def tearDown(self):
        self.dir.cleanup()

    def test_creates_file_and_cleans_up(self):
        out = sc.publish_new_file(self.root / "model.3dm", ".3dm", lambda tmp: tmp.write_text("ok"))
        self.assertEqual(out.read_text(), "ok")
        self.assertEqual(os.listdir(self.root), ["model.3dm"])

    def test_refuses_existing_file(self):
        target = self.root / "model.blend"
        target.write_text("keep")
        with self.assertRaisesRegex(sc.SceneError, "overwrite"):
            sc.publish_new_file(target, ".blend", lambda tmp: tmp.write_text("new"))
        self.assertEqual(target.read_text(), "keep")

    def test_refuses_file_created_during_export(self):
        target = self.root / "model.3dm"

        def write(tmp):
            tmp.write_text("new")
            target.write_text("someone else")

        with self.assertRaisesRegex(sc.SceneError, "overwrite"):
            sc.publish_new_file(target, ".3dm", write)
        self.assertEqual(target.read_text(), "someone else")
        self.assertEqual(os.listdir(self.root), ["model.3dm"])

    def test_failed_check_leaves_no_output(self):
        def write(tmp):
            tmp.write_text("broken")
            raise sc.SceneError("check failed")

        with self.assertRaises(sc.SceneError):
            sc.publish_new_file(self.root / "model.3dm", ".3dm", write)
        self.assertEqual(os.listdir(self.root), [])

    def test_output_path_rules(self):
        with self.assertRaisesRegex(sc.SceneError, "must end with"):
            sc.check_new_output(self.root / "model.obj", ".3dm")
        with self.assertRaisesRegex(sc.SceneError, "folder does not exist"):
            sc.check_new_output(self.root / "missing" / "model.3dm", ".3dm")
        link = self.root / "dangling.3dm"
        link.symlink_to(self.root / "nowhere")
        with self.assertRaisesRegex(sc.SceneError, "overwrite"):
            sc.check_new_output(link, ".3dm")


if __name__ == "__main__":
    unittest.main()
