"""Synthetic files only. The demo has no power to approve a user's scan."""
import base64
import io
import importlib.util
import json
import runpy
from pathlib import Path
import struct
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import build
import cloud
import review
import viewer
import scene


class ViewerTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.case = Path(temp.name) / "room"
        review.demo(self.case)
        self.doc = json.loads((self.case / "details.json").read_text())

    def fixture(self):
        data = review.inspect(self.case)
        approval = dict(review_id=data["review_id"], decision="approved", confirmed=True,
                        anchors=data["config"]["anchors"], mode="overlay")
        # Only for the synthetic test room.
        path = self.case / "approval.json"
        path.write_text(json.dumps(approval))
        build.build(self.case, path, self.case / "model")

    def test_round_trip(self):
        self.fixture()
        html = self.case / "room.html"
        detail_scene = self.case / "detailed.json"
        viewer.create(self.case, html, scene_out=detail_scene)
        self.assertEqual(len(scene.load_scene(detail_scene).objects), 26)
        self.assertEqual(html.read_bytes(), viewer.demo_html().encode())
        data = json.loads(html.read_text().split('id="payload">')[1].split('</script>')[0])
        self.assertEqual(len(data["items"]), 6)
        self.assertEqual(len(data["photos"]), 7)
        self.assertTrue(all(x.startswith("data:image/jpeg;base64,") for x in data["photos"]))
        self.assertEqual(len(base64.b64decode(data["cloud"])), data["count"] * 15)
        self.assertTrue(0 < data["count"] <= data["total"])
        self.assertEqual(data["total"], 45076)
        self.assertGreater(len(data["boxes"]), 10)
        self.assertNotIn(str(self.case), html.read_text())
        with self.assertRaises(ValueError):
            viewer.create(self.case, html)

    def test_published_home_has_two_views_and_the_matching_rhino_download(self):
        root = Path(__file__).resolve().parents[1]
        generate = runpy.run_path(str(root / "examples/home/generate.py"))
        def payload(html):
            return json.loads(html.split('id="payload">')[1].split('</script>')[0])

        published = payload((root / "docs/home.html").read_text(encoding="utf-8"))
        self.assertTrue(base64.b64decode(published["glb"], validate=True).startswith(b"glTF"))
        cad = base64.b64decode(published.pop("download3dm"), validate=True)
        self.assertEqual(published, payload(generate["demo"]()))
        self.assertTrue(published["synthetic"])
        self.assertEqual(len(published["spaces"]), 2)
        self.assertEqual(len(published["boxes"]), 13)
        self.assertTrue(cad.startswith(b"3D Geometry File Format"))
        if importlib.util.find_spec("rhino3dm"):
            import export_rhino
            home = self.case / "other"
            home.mkdir()
            generate["example"](home)
            path = home / "home.3dm"
            path.write_bytes(cad)
            expected = scene.validate_scene(build.room_scene(review.inspect(home)))
            export_rhino.check_model(str(path), expected)

    def test_metrics_use_interior_millimetres_and_not_the_bounding_box(self):
        metrics = viewer.dimensions([40, 100, -20, 3376.9, 3303.3, 2412.7])
        self.assertAlmostEqual(metrics['area'], 3.3369 * 3.2033)
        self.assertAlmostEqual(metrics['volume'], 3.3369 * 3.2033 * 2.4327)
        data = review.inspect(self.case)
        payload, _ = viewer.pack(self.case, data, build.room_scene(data))
        self.assertEqual(payload['dimensions'], viewer.dimensions(payload['frame']))
        self.assertNotEqual(payload['dimensions'], viewer.dimensions(payload['bounds']))

    def test_home_sizes_exclude_partitions_and_ignore_camera_only_targets(self):
        example = runpy.run_path(str(Path(__file__).resolve().parents[1] / "examples/home/generate.py"))
        with tempfile.TemporaryDirectory() as root:
            home = Path(root)
            example['example'](home)
            data = review.inspect(home)
            def pack():
                return viewer.pack(home, data, build.room_scene(data))[0]
            payload = pack()
            self.assertAlmostEqual(payload['dimensions']['area'], 25.84)
            self.assertAlmostEqual(payload['dimensions']['volume'], 67.184)
            self.assertAlmostEqual(payload['spaces'][0]['dimensions']['area'], 14.82)
            self.assertAlmostEqual(payload['spaces'][1]['dimensions']['area'], 11.02)
            zones = data['config']['spaces']
            zones[0]['clear_z_mm'][1] = 2300
            self.assertNotIn('height', pack()['dimensions'])
            self.assertAlmostEqual(pack()['dimensions']['volume'], 14.82*2.3+11.02*2.6)
            zones[0]['rect_mm'][2] = 4150
            with self.assertRaisesRegex(ValueError, "overlap|intersect"):
                pack()
            zones[0]['rect_mm'][2] = 3900
            zones[1].pop('clear_z_mm')
            self.assertNotIn('dimensions', pack())
            self.assertNotIn('dimensions', pack()['spaces'][1])

    def test_portable_model_uses_meters_y_up_and_has_no_survey_data(self):
        data = review.inspect(self.case)
        payload, _ = viewer.pack(self.case, data, build.room_scene(data))
        glb = base64.b64decode(payload['glb'], validate=True)
        self.assertEqual(struct.unpack_from('<4sII', glb), (b'glTF', 2, len(glb)))
        n, kind = struct.unpack_from('<I4s', glb, 12)
        self.assertEqual(kind, b'JSON')
        doc = json.loads(glb[20:20+n])
        self.assertNotIn('images', doc)
        self.assertEqual(len(doc['nodes']), len(payload['boxes']))
        for node, (_, _, x, y, z, u, v, w) in zip(doc['nodes'], payload['boxes']):
            self.assertEqual(node['translation'], [(x+u)/2000, (z+w)/2000, -(y+v)/2000])
            self.assertEqual(node['scale'], [(u-x)/1000, (w-z)/1000, (v-y)/1000])
        self.assertEqual(struct.unpack_from('<I4s', glb, 20+n), (len(glb)-28-n, b'BIN\0'))
        self.assertNotIn(self.doc['items'][0]['note'].encode(), glb)

    def test_stale(self):
        out = self.case / "room.html"
        with self.assertRaises((ValueError, FileNotFoundError)):
            viewer.create(self.case, out)
        self.fixture()
        with (self.case / "scan.ply").open("a") as f:
            f.write("\n")
        with self.assertRaisesRegex(ValueError, "review"):
            viewer.create(self.case, out)
        self.assertFalse(out.exists())

    @unittest.skipUnless(importlib.util.find_spec("rhino3dm"), "requires rhino3dm")
    def test_only_the_approved_room_gets_a_checked_download(self):
        import export_rhino
        out = self.case / "final.html"
        review.prepare(self.case, lang="pl")
        html = (self.case / "review.html").read_text()
        self.assertNotIn('"download3dm":', html)
        with self.assertRaises((ValueError, FileNotFoundError)):
            viewer.create(self.case, out, with_3dm=True)
        self.fixture()
        scene_path = self.case / "detailed.json"
        viewer.create(self.case, out, scene_out=scene_path, with_3dm=True)
        payload = json.loads(out.read_text().split('id="payload">')[1].split('</script>')[0])
        self.assertEqual(payload["lang"], "pl")
        file = self.case / "download.3dm"
        file.write_bytes(base64.b64decode(payload["download3dm"], validate=True))
        export_rhino.check_model(str(file), scene.load_scene(scene_path))
        self.assertEqual(len(payload["boxes"]), 26)
        self.assertNotIn(str(self.case).encode(), file.read_bytes())
        self.assertNotIn("download3dm", json.loads(
            viewer.demo_html().split('id="payload">')[1].split('</script>')[0]))

    def test_reject_bad_evidence(self):
        obj = self.doc["items"][0]
        for edit in [{"at_mm":[0,1]}, {"status":"certain"}, {"id":"D01"},
                     {"at_mm":[99000,900,123]}, {"photos":[{"file":"../plan.png"}]},
                     {"photos":[{"file":"window.jpg","point":[0,2]}]},
                     {"parts":[[1,2,3,4,0,6]]}]:
            with self.subTest(edit=edit), self.assertRaises(ValueError):
                viewer.inventory(self.case, {**self.doc, "items":[{**obj, **edit}, *self.doc["items"][1:]]},
                                 [0,0,0,4800,3400,2600])
        (self.case / "photos" / "link.jpg").symlink_to(self.case / "plan.png")
        obj["photos"] = [{"file":"link.jpg"}]
        with self.assertRaises(ValueError):
            viewer.inventory(self.case, self.doc, [0,0,0,4800,3400,2600])

    def test_custom_detail_no_photo_script_escape(self):
        self.fixture()
        obj = dict(id="T07", name="Desk", kind="Worktop", status="unverified",
                   at_mm=[3000,3000,740], note="</script><script>alert('example')</script>")
        (self.case / "details.json").write_text(json.dumps({"title":"Other room","items":[obj]}))
        out = self.case / "room.html"
        viewer.create(self.case, out)
        self.assertIn("Worktop", out.read_text())
        self.assertNotIn("</script><script>alert(",out.read_text())

    def test_colors_use_ply_property_names(self):
        header = b"ply\nformat binary_little_endian 1.0\nelement vertex 1\nproperty float z\nproperty uchar green\nproperty float x\nproperty uchar red\nproperty float y\nproperty uchar blue\nend_header\n"
        raw = header + struct.pack("<fBfBfB", 3, 5, 1, 4, 2, 6)
        self.assertEqual(list(cloud.ply(io.BytesIO(raw))), [(1,2,3)])
        self.assertEqual(list(cloud.ply(io.BytesIO(raw), color=True)), [(1,2,3,4,5,6)])
        f = self.case / "rgb.ply"
        f.write_bytes(raw)
        self.assertEqual(list(cloud.points(f, {"units":"cm","up":"y"}, color=True)),
                         [(10,-30,20,4,5,6)])

    def test_where_the_tape_started(self):
        frame = [-250, 480, -30, 3780, 4090, 2450]
        record = {"id":"A", "wall":"east", "offset_mm":600, "height_mm":1010}
        self.assertEqual(viewer.position(record, frame), [3780,1080,980])
        self.assertEqual(viewer.position(dict(record, wall="north"), frame), [350,4090,980])
        for bad in [{"offset_mm":5000}, {"height_mm":-1}, {"at_mm":[0,0,0]}]:
            with self.assertRaises(ValueError):
                viewer.position({**record, **bad}, frame)

    def test_conflicting_door(self):
        expected = review.inspect(self.case)["openings"]
        self.assertEqual(expected[0]["hits"],0)
        file = self.case / "survey.json"
        data = json.loads(file.read_text())
        data["room"]["openings"][0]["at_mm"] += 600
        file.write_text(json.dumps(data))
        door = review.inspect(self.case)["openings"][0]
        self.assertGreaterEqual(door["hits"],100)
        self.assertAlmostEqual(door["line"][0][0]-expected[0]["line"][0][0],600)
