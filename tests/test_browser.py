"""Optional offline UI regression. Set LIDAR_CHROME_BIN to a Chromium executable."""

import base64
import math
import os
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import viewer


@unittest.skipUnless(os.environ.get("LIDAR_CHROME_BIN"), "set LIDAR_CHROME_BIN for browser tests")
class OfflineViewer(unittest.TestCase):
    def exercise(self, items, assertion):
        bounds = [-1500, -1200, 0, 1500, 1200, 2400]
        # Two samples project onto the same pixel. The second lies behind the first.
        a, t = map(math.radians, [29, 31])
        ray = [math.sin(a)*math.cos(t), -math.cos(a)*math.cos(t), math.sin(t)]
        buf = b"".join(struct.pack("<3f3B", -d*ray[0], -d*ray[1], 1200-d*ray[2], 123, 123, 123)
                       for d in (0, 320))
        page = viewer.render(dict(title="Fictional", items=items, photos=[], boxes=[], bounds=bounds,
                                  frame=bounds, count=2, cloud=base64.b64encode(buf).decode()))
        page = page.replace("<head>", """<head><script>
          window.onerror=()=>document.documentElement.dataset.failed="yes";
        </script>""").replace("</body>", """<script>
          draw();positionPhoto();blend(100);
          pointer=[.5,.5];draw();
          if($('pick').hidden || picked[2]!==1200)throw Error('wrong point');
          pointer=[0,0];draw();
          if(!$('pick').hidden || picked!==null)throw Error('expected blank area');
          """ + assertion + """
          document.documentElement.dataset.check='passed';
        </script></body>""")
        with tempfile.TemporaryDirectory() as root:
            html = Path(root) / "room.html"
            html.write_text(page, encoding="utf-8")
            cmd = [os.environ["LIDAR_CHROME_BIN"], "--headless", "--no-first-run",
                   "--disable-extensions", "--disable-background-networking", "--dump-dom",
                   "--user-data-dir=" + root, "--virtual-time-budget=500", html.as_uri()]
            output = subprocess.run(cmd, check=True, timeout=30, capture_output=True).stdout
            self.assertTrue(b'data-check="passed"' in output and b'data-failed="yes"' not in output)

    def test_empty_room(self):
        self.exercise([], "step(1);focusDetail(false);")

    def test_unplaced_record(self):
        obj = dict(id="P1", kind="Plate", name="Plate", at=None, photos=[], parts=[], dims=[],
                   note="Uncertain", status="unverified")
        self.exercise([obj], "if(!markers[0].hidden)throw Error('invented marker');")
