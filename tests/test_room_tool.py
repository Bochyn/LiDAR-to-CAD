"""Exercise the agent's real commands, including a revision before any approval."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import review


class RoomTool(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.source = self.root / "fixture"
        self.case = self.root / "private room"
        review.demo(self.source)
        self.page = self.case / "review.html"

    def run_tool(self, *args, error=False):
        result = subprocess.run([sys.executable, ROOT / "scripts/room_tool.py", *args],
                                text=True, capture_output=True, timeout=30)
        self.assertEqual(result.returncode, int(error), result.stderr)
        return json.loads(result.stderr if error else result.stdout)

    def start(self):
        return self.run_tool("start", self.source / "scan.ply", self.case, "--up", "z",
                             "--units", "m", "--want", "Outlet")

    def test_wall_limit_reaches_the_review_and_status(self):
        args = ("start", self.source / "scan.ply", self.case, "--up", "z", "--units", "m")
        self.run_tool(*args, "--wall-tolerance-mm", "60", error=True)
        self.assertFalse(self.case.exists())
        first = self.run_tool(*args, "--wall-tolerance-mm", "10")
        self.assertEqual(first["checks"]["state"], "unchecked")
        self.assertIsNone(first["checks"]["tolerance_mm"])
        self.assertEqual(len(first["wall_checks"]), 4)
        self.assertTrue(any(f["state"] == "exceeded" for f in first["wall_checks"]))
        self.assertEqual(first, self.run_tool("status", self.case))

    def payload(self):
        page = self.page.read_text(encoding="utf-8")
        self.assertLess(page.index('id="studio"'), page.index('id="checks"'))
        return json.loads(page.split('id="payload">')[1].split("</script>", 1)[0])

    def test_start_then_update_one_file_with_wall_photo_and_new_geometry(self):
        first = self.start()
        self.assertEqual(first["view"], "cloud+proposal")
        self.assertEqual(first["iteration"]["missing"], ["Outlet"])
        self.assertEqual(first["iteration"]["dimensions"], "unchecked")
        self.assertTrue(self.payload()["preview"])
        self.assertTrue(self.payload()["boxes"])
        self.assertGreater(self.payload()["count"], 100)
        self.assertEqual(self.payload()["walls"], [])
        self.assertEqual(first, self.run_tool("status", self.case))
        shot = self.source / "photos" / "west.jpg"
        original = shot.read_bytes()
        args = ("update", self.case, "--photo", shot, "--wall", "west",
                "--ask", "Confirm the outlet height.", "--change", "Wall linked.")
        second = self.run_tool(*args)
        self.assertEqual(first["review"], second["review"])
        self.assertEqual(first["review_id"], second["review_id"])
        self.assertNotEqual(first["inventory_id"], second["inventory_id"])
        self.assertEqual(shot.read_bytes(), original)
        self.assertEqual(second, self.run_tool(*args))
        self.assertEqual(len(self.payload()["walls"]), 1)
        self.assertTrue(self.payload()["walls"][0][1].startswith("data:image/jpeg;base64,"))
        self.assertEqual(self.payload()["iteration"]["number"], 2)
        self.assertEqual(self.payload()["items"], [])
        before = self.payload()["boxes"]
        survey = self.case / "survey.json"
        cfg = json.loads(survey.read_text())
        cfg["room"]["openings"] = [dict(id="D01", wall="south", at_mm=550, width_mm=850,
                                        bottom_mm=0, top_mm=2040, evidence="Synthetic check")]
        survey.write_text(json.dumps(cfg))
        self.assertIn("outdated", self.run_tool("status", self.case, error=True)["error"])
        third = self.run_tool("update", self.case)
        self.assertNotEqual(first["review_id"], third["review_id"])
        self.assertNotEqual(before, self.payload()["boxes"])
        self.assertNotEqual(third["iteration"]["ask"], second["iteration"]["ask"])
        self.assertFalse(any((self.case / n).exists() for n in ("room.html", "approval.json", "model")))

    def test_request_confirmation_is_explicit_and_never_approves(self):
        review.demo(self.case)
        first = self.run_tool("update", self.case, "--lang", "pl", "--ask", "Podeślij zdjęcie.")
        self.assertFalse(first["iteration"]["request_confirmation"])
        args = ("update", self.case, "--request-confirmation")
        self.run_tool(*args, "--ask", "Another task", error=True)
        end = self.run_tool(*args)
        self.assertTrue(end["iteration"]["request_confirmation"])
        self.assertFalse(end["iteration"]["ask"])
        self.assertEqual(self.run_tool("status", self.case), end)
        self.assertEqual(self.run_tool(*args), end)
        self.assertEqual(first["review_id"], end["review_id"])
        self.assertFalse(any((self.case / n).exists() for n in ("approval.json", "model")))
        updated = self.run_tool("update", self.case, "--wall", "north", "--photo",
                                self.source / "photos" / "west.jpg", "--ask", "Zmierz parapet.")
        self.assertFalse(updated["iteration"]["request_confirmation"])
        self.assertEqual(updated["iteration"]["ask"], "Zmierz parapet.")
        self.run_tool(*args, "--wall", "east", "--photo", self.source / "photos" / "west.jpg", error=True)
        self.assertEqual(updated, self.run_tool("status", self.case))
        doc = self.case / "details.json"
        doc.write_text(doc.read_text() + " ")
        self.assertIn("update", self.run_tool(*args, error=True)["error"])

    def test_weak_wall_guidance_asks_for_evidence_once(self):
        first = self.start()["iteration"]
        self.assertIn("photo", first["ask"])
        self.assertTrue(first["change"])
        self.assertTrue(first["wall"])
        second = self.run_tool("update", self.case, "--wall", first["wall"].lower(),
                               "--photo", self.source / "photos" / "west.jpg")["iteration"]
        self.assertNotEqual(second["wall"], first["wall"])
        self.assertNotEqual(second["ask"], first["ask"])
        self.assertEqual(second, self.run_tool("update", self.case)["iteration"])

    def test_low_support_gets_a_wall_photo_instead_of_a_general_question(self):
        self.start()
        report = review.inspect(self.case)
        q = report["quality"]
        q["flags"] = ["Obstruction"]
        q["details"] = []
        wall = next(f for f in q["surfaces"] if f["name"] == "West")
        wall["percent"] = 20
        step = review.iteration(self.case, report, None, None, lang="pl")
        self.assertEqual(step["wall"], "West")
        self.assertIn("zdjęcie", step["ask"])
        self.assertIn("narożniki", step["change"])
        self.assertFalse(step["request_confirmation"])

    def test_missing_ceiling_keeps_xyz_volume_without_a_fake_model(self):
        scan = self.root / "partial.xyz"
        scan.write_text("".join(f"{i} 0 {h}\n{i} 2 {h}\n" for i in range(4) for h in (0, 0.6, 1.2)))
        self.case.mkdir()
        (self.case / "scan.xyz").write_bytes(scan.read_bytes())
        (self.case / "survey.json").write_text('{"units":"m","up":"z","slice_mm":[400,800]}')
        result = self.run_tool("update", self.case)
        self.assertEqual(result["view"], "cloud")
        payload = self.payload()
        self.assertEqual(payload["boxes"], [])
        self.assertEqual(payload["count"], 24)
        self.assertFalse(payload["colored"])

    def test_guidance_stays_in_the_persons_language_after_a_photo(self):
        opts = ("start", self.source / "scan.ply", self.case, "--up", "z",
                "--units", "m", "--lang", "pl", "--want", "Drzwi", "--focus-wall", "east")
        first = self.run_tool(*opts)
        self.assertIn("zdjęcie", first["iteration"]["ask"])
        self.assertEqual(self.payload()["lang"], "pl")
        self.assertEqual(self.payload()["iteration"]["wall"], "East")
        proof = first["inspection"]
        self.assertEqual(proof["row_2"], ["north", "east"])
        self.assertEqual(proof["row_3"], ["south", "west"])
        self.assertTrue(Path(proof["path"]).read_bytes().startswith(b"\x89PNG"))
        shot = self.source / "photos" / "west.jpg"
        result = self.run_tool("update", self.case, "--wall", "east", "--photo", shot)
        self.assertEqual(self.payload()["lang"], "pl")
        self.assertNotEqual(first["iteration"]["ask"], result["iteration"]["ask"])
        self.assertNotIn("wall", result["iteration"]["ask"])
        self.assertEqual(self.run_tool("update", self.case), result)
        self.assertEqual(self.run_tool("status", self.case), result)
        Path(proof["path"]).write_bytes(b"edited")
        self.assertIn("inspection", self.run_tool("status", self.case, error=True)["error"])

    def test_home_does_not_guess_one_big_room_or_make_up_adjacency(self):
        initial = self.run_tool("start", self.source / "scan.ply", self.case, "--home",
                                "--units", "m", "--up", "z", "--lang", "pl")
        self.assertEqual(initial["view"], "cloud")
        self.assertEqual(initial["wall_checks"], [])
        self.assertNotIn("row_2", initial["inspection"])
        self.assertEqual(self.payload()["boxes"], [])
        self.assertNotIn("room", json.loads((self.case / "survey.json").read_text()))
        path = self.case / "survey.json"
        cfg = json.loads(path.read_text())
        cfg["spaces"] = [{"name": "Salon", "rect_mm": [-1400,-1200,0,1100]},
                         {"name": "Hol", "rect_mm": [0,-1200,1300,1100]}]
        path.write_text(json.dumps(cfg))
        self.run_tool("update", self.case)
        self.assertEqual(self.payload()["spaces"], cfg["spaces"])
        for bad in ([-10,1,1,1], [1,1,400000,500000], [1,2,3], [0,0,False,4]):
            cfg["spaces"][0]["rect_mm"] = bad
            path.write_text(json.dumps(cfg))
            self.run_tool("update", self.case, error=True)
        self.assertFalse((self.case / "model").exists())

    def test_wall_photo_extension_matches_png_signature(self):
        self.start()
        source = self.source / "plan.png"
        self.run_tool("update", self.case, "--wall", "north", "--photo", source)
        record = json.loads((self.case / "details.json").read_text())["wall_photos"][0]
        photo = self.case / "photos" / record["file"]
        self.assertEqual(photo.suffix, ".png")
        self.assertEqual(photo.read_bytes(), source.read_bytes())
        self.assertTrue(self.payload()["walls"][0][1].startswith("data:image/png;base64,"))

    def test_photo_rejection_and_text_escaping(self):
        self.start()
        bad = self.root / "bad.jpg"
        bad.write_bytes(b"\xff\xd8\xffExif\0\0GPS\xff\xd9")
        old = self.page.read_bytes()
        self.assertIn("EXIF", self.run_tool("update", self.case, "--photo", bad,
                                           "--wall", "east", error=True)["error"])
        good = self.source / "photos" / "west.jpg"
        self.assertIn("Unknown ID", self.run_tool("update", self.case, "--photo", good,
                                                 "--item", "missing", error=True)["error"])
        self.assertEqual(old, self.page.read_bytes())
        msg = '</script><img src="https://invalid.example/">'
        self.run_tool("update", self.case, "--ask", msg)
        self.assertEqual(self.payload()["iteration"]["ask"], msg)
        self.assertNotIn(msg, self.page.read_text())
        self.assertFalse((self.case / "model").exists())

    def test_existing_item_links_photos_without_placing_an_unknown_marker(self):
        self.start()
        item = {"id":"G01", "name":"Left of window", "kind":"Outlet", "wall":"north",
                "status":"unverified", "note":"No measurement yet"}
        (self.case / "details.json").write_text(json.dumps({"title":"Study", "items":[item]}))
        photo = self.source / "photos" / "outlet.jpg"
        partial = self.run_tool("update", self.case, "--item", "G01", "--photo", photo)
        self.assertEqual(partial["iteration"]["missing"], ["Outlet"])
        self.assertIn("above the floor", partial["iteration"]["ask"])
        self.assertIn("Left of window", partial["iteration"]["ask"])
        self.assertEqual(partial["iteration"]["wall"], "North")
        self.assertIsNone(self.payload()["items"][0]["at"])
        self.assertEqual(self.payload()["items"][0]["photos"], [[0, None]])
        doc = json.loads((self.case / "details.json").read_text())
        doc["items"][0].update(status="measured", height_mm=340, offset_mm=1000, size_mm=[85,85,18])
        (self.case / "details.json").write_text(json.dumps(doc))
        located = self.run_tool("update", self.case)
        self.assertEqual(located["iteration"]["missing"], [])
        self.assertEqual(self.payload()["items"][0]["parts"], ["G01-1"])
        self.assertEqual(located["review_id"],partial["review_id"])
