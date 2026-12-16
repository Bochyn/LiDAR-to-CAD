"""Optional offline UI regression. Set LIDAR_CHROME_BIN to a Chromium executable."""

import base64
import json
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
import review
from room import room_scene


@unittest.skipUnless(os.environ.get("LIDAR_CHROME_BIN"), "set LIDAR_CHROME_BIN for browser tests")
class OfflineViewer(unittest.TestCase):
    def test_interactive_review_before_approval(self):
        with tempfile.TemporaryDirectory() as root:
            case = Path(root) / "room"
            review.demo(case)
            survey = case / "survey.json"
            cfg = json.loads(survey.read_text())
            cfg["wall_tolerance_mm"] = 10
            survey.write_text(json.dumps(cfg))
            review.prepare(case, ask="Check the window.")
            path = case / "review.html"
            html = path.read_text(encoding="utf-8").replace("</body>", """<script>
              const stage = document.getElementById('studio').shadowRoot;
              const find = id => stage.getElementById(id);
              if (!find('geometry').width || find('mix').value !== '78') throw Error('overlay');
              if (find('task').textContent !== 'Check the window.') throw Error('action');
              if (document.getElementById('technical').open || find('download')) throw Error('preview');
              if (document.getElementById('download').download !== 'preview.glb') throw Error('3D snapshot');
              if (!find('roomDims').textContent.includes('m³')) throw Error('missing volume');
              if (find('roomDims').children.length !== 5) throw Error('missing measurements');
              if (!find('scaleNote').offsetHeight || !find('scaleNote').textContent.includes('on site'))
                throw Error('missing on-site check');
              document.getElementById('technicalTitle').click();
              if (!document.getElementById('technical').open) throw Error('plan');
              if (plane().name !== 'East') throw Error('missing worst wall');
              const choose = name => {
                $('plane').selectedIndex = planes.findIndex(f => f.name === name);
                $('plane').onchange();
              };
              choose('East');
              if (!$('wallFit').offsetHeight || !$('wallFit').textContent.includes('10 mm')) throw Error('wall fit');
              const c=$('coverage'),ctx=c.getContext('2d');
              let dots=0;
              for(let j=0;j<11;j++)for(let i=0;i<14;i++){
                const pixel=ctx.getImageData((i+.5)*c.width/14-1,(j+.5)*c.height/11-1,1,1).data;
                if(pixel[0]===255&&pixel[1]===255&&pixel[2]===255)dots++;
              }
              if(dots!==77) throw Error('unexpected number of over-limit markers');
              choose('Floor');
              if ($('wallFit').offsetHeight) throw Error('stale wall fit');
              const first = find('photo').src;
              find('next').click();
              if (!first.startsWith('data:image') || find('photo').src === first) throw Error('photo');
              if (find('feedback') || find('gaps')) throw Error('delegated triage');
              if (!document.getElementById('decision').hidden) throw Error('early confirmation');
              if (document.getElementById('approve').offsetWidth) throw Error('early approval');
              if (find('task').getBoundingClientRect().top >= find('roomDims').getBoundingClientRect().top)
                throw Error('request buried below measurements');
              document.querySelector('#tape .locate').click();
              if (!document.getElementById('where').textContent) throw Error('section');
              document.documentElement.dataset.check = 'passed';
            </script></body>""")
            self.check_html(html)
            self.assertFalse((case / "model").exists())

    def test_polish_advice_when_the_agent_needs_another_section(self):
        with tempfile.TemporaryDirectory() as root:
            case = Path(root) / "room"
            review.demo(case)
            survey = case / "survey.json"
            data = review.inspect(case)
            cfg = data["config"]
            cfg["layout"] = room_scene(data)["objects"]
            del cfg["room"]
            cfg["wall_tolerance_mm"] = 10
            survey.write_text(json.dumps(cfg))
            report = review.prepare(case, lang="pl")
            self.assertFalse(report["iteration"]["ask"])
            page = (case / "review.html").read_text(encoding="utf-8")
            self.check_html(page.replace("</body>", """<script>
              if (!$('advice').textContent.includes('przekroju')) throw Error('missing advice');
              if (!$('mapLabels').textContent.includes('Styk')) throw Error('mislabelled junction');
              if (!$('wallFit').textContent.includes('Drugą stronę')) throw Error('missing face scope');
              document.documentElement.dataset.check = 'passed';
            </script></body>"""))

    def test_decision_is_offered_only_when_the_agent_requests_it(self):
        with tempfile.TemporaryDirectory() as root:
            case = Path(root) / "room"
            review.demo(case)
            review.prepare(case, lang="pl")
            review.prepare(case, request_confirmation=True)
            page = (case / "review.html").read_text(encoding="utf-8")
            self.check_html(page.replace("</body>", """<script>
              const studio = $('studio').shadowRoot;
              if ($('decision').hidden || !$('decisionTitle').offsetWidth) throw Error('missing decision');
              if (studio.getElementById('task').offsetHeight) throw Error('another request');
              if (!$('approve').disabled || $('orientation').checked || $('units').checked)
                throw Error('agent signed on behalf of user');
              document.documentElement.dataset.check = 'passed';
            </script></body>"""))
            self.assertFalse((case / "approval.json").exists())
            self.assertFalse((case / "model").exists())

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
        self.check_html(page)

    def check_html(self, page):
        with tempfile.TemporaryDirectory() as root:
            html = Path(root) / "room.html"
            html.write_text(page, encoding="utf-8")
            cmd = [os.environ["LIDAR_CHROME_BIN"], "--headless", "--no-first-run",
                   "--disable-extensions", "--disable-background-networking", "--disable-webgl", "--dump-dom",
                   "--user-data-dir=" + root, "--virtual-time-budget=500", html.as_uri()]
            output = subprocess.run(cmd, check=True, timeout=30, capture_output=True).stdout
            self.assertTrue(b'data-check="passed"' in output and b'data-failed="yes"' not in output)

    def test_fictional_home_offers_both_downloads_and_clear_dimensions(self):
        path = Path(__file__).resolve().parents[1] / "docs" / "home.html"
        html = path.read_text(encoding="utf-8").replace("</body>", """<script>
          for(const [id, file, magic] of [['download', 'model.glb', 'glTF'], ['rhino', 'model.3dm', '3D Geom']]){
            const a=$(id);
            if(!a.offsetWidth || a.download!==file || !atob(a.href.split(',')[1]).startsWith(magic))
              throw Error('missing download '+id);
          }
          if(!$('roomDims').textContent.includes('25.84 m²')) throw Error('floor area');
          $('space').value='1';$('space').onchange();
          if(!$('roomDims').textContent.includes('28.65 m³')) throw Error('room volume');
          if(!$('scaleNote').offsetHeight || !$('scaleNote').textContent.includes('on site'))
            throw Error('missing on-site check');
          $('fit').click();
          if(!$('roomDims').textContent.includes('67.18 m³')) throw Error('reset');
          document.documentElement.dataset.check='passed';
        </script></body>""")
        self.check_html(html)

    def test_empty_room(self):
        self.exercise([], "step(1);focusDetail(false);")

    def test_unplaced_record(self):
        obj = dict(id="P1", kind="Plate", name="Plate", at=None, photos=[], parts=[], dims=[],
                   note="Uncertain", status="unverified")
        self.exercise([obj], "if(!markers[0].hidden)throw Error('invented marker');")
