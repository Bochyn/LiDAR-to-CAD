"""Run in the optional IFC environment as well as the dependency-free suite."""

import importlib.util
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import scene


@unittest.skipUnless(importlib.util.find_spec("ifcopenshell"), "optional IfcOpenShell")
class Ifc(unittest.TestCase):
    def test_roundtrip(self):
        import export_ifc
        import ifcopenshell
        import ifcopenshell.validate

        def box(name, layer, lo, hi):
            return dict(
                id=name,
                layer=layer,
                min=lo,
                max=hi,
                status="assumed",
                evidence="Szerokość z inwentaryzacji",
            )

        data = dict(
            schema=1,
            units="mm",
            review_id="demo",
            objects=[
                box("West", "Walls", [-130, -40, 0], [0, 3600, 2520]),
                box("Floor", "Slabs", [0, 0, -180], [4000, 3500, 0]),
                box("Grzejnik", "Details", [0, 300, 450], [100, 1200, 1050]),
            ],
        )
        model = scene.validate_scene(data)
        with tempfile.TemporaryDirectory() as root:
            out = Path(root) / "survey.ifc"
            export_ifc.export(model, out)
            f = ifcopenshell.open(str(out))
            logger = ifcopenshell.validate.json_logger()
            ifcopenshell.validate.validate(f, logger)
            self.assertFalse(logger.statements, logger.statements[:2])
            self.assertEqual(len(f.by_type("IfcWall")), 1)
            self.assertEqual(len(f.by_type("IfcSlab")), 1)
            self.assertEqual(len(f.by_type("IfcBuildingElementProxy")), 1)
            with self.assertRaises(ValueError):
                export_ifc.export(model, out)
            data["objects"][2]["max"][0] += 2
            with self.assertRaisesRegex(ValueError, "bounds"):
                export_ifc.check(scene.validate_scene(data), out)
