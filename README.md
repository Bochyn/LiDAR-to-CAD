# LiDAR to CAD

**Scan one room. Give the files to your agent. Open `room.html` and walk through the details.**

[Download the example and field guide (ZIP)](https://github.com/Bochyn/lidar-to-cad/archive/refs/tags/v0.2.1.zip) · [Copy the prompt](#copy-this-into-your-agent) · [What to capture](references/capture.md)

Unzip the folder and open `docs/room.html` in a desktop browser. Press **←** and **→** to move between the window, sill, outlets, door and switch. Select **Outlet** to see two plates. Pick **G01**, try **Close-up**, then drag the slider from the model to the original points. Both layers share the same camera. Each of the two views shows the same plate. All demo images are rendered.

![The interactive room viewer with a selected window, 3D cutaway, reference render and dimensions.](docs/viewer.png)

I built this workflow while surveying an apartment with an iPhone, a tape measure and an AI coding agent. I wanted to click any fitting in my model and get back to the photo and measurement I used to place it.

This repository contains the MIT-licensed skill, local tools and a **fictional room** with rendered reference images. Python 3.10+ and a browser are enough to generate and use the viewer. You can also export editable solids to Blender or Rhino. There is no hosted service, telemetry or API key in the tools. Your scanning app and coding agent are your choice.

## Copy this into your agent

Use a coding agent that can run Python and read local files. Give it a new private folder **outside the repository**. Your agent prepares the files and runs the commands.

```text
Clone https://github.com/Bochyn/lidar-to-cad.git at tag v0.2.1 into a
new folder if needed. Read SKILL.md and follow it. I want a private,
standalone room.html like the example. Work on copies. Ask before
sending anything to another service. Never publish my survey.

Start with one room. Ask where my files are, what I want to inspect and
whether I am still there. If I have no scan, guide me through a trial
point cloud export. Ask for my dimensioned sketch, tape or laser readings,
wall photos and close-ups. Identify the most useful missing evidence.

Show me the plan on the scan or a scan-only section. Highlight the
openings and the largest measurement discrepancy in mm. Wait for my own
approval.json. Then build the model and link my window, door, sill,
outlets, switches and any other requested items to their photos and
dimensions. Use references/viewer.md to create details.json yourself.

Generate room.html. Verify that I can step through the items, zoom a
photo and compare the plan, model and point cloud. Explain uncertainties.
Only export CAD files if I ask.
```

Already cloned? Point your agent at [SKILL.md](SKILL.md). Keep this folder together for tools that discover skills by directory. Start with the available evidence. Your agent can write the additional code for an unusual room.

## What to bring back

Open `docs/field-guide.html` from the [unzipped kit](https://github.com/Bochyn/lidar-to-cad/archive/refs/tags/v0.2.1.zip) in a browser. Check a sample export, record your readings and save a personal prompt and CSV before closing the page. The form keeps your input in memory only.

1. **Point cloud.** On a LiDAR-equipped iPhone try [Modelar](https://apps.apple.com/app/id1572844190) for a free point cloud export, or use [LiDAR Scanner](https://github.com/Dominik-Hagmann/lidar-scanner-ios) for an open-source capture route that requires a Mac and Xcode. Already using [Polycam](https://learn.poly.cam/hc/en-us/articles/27756102599572-What-File-Types-Can-Polycam-Export)? Check your plan for point cloud export. Try a corner and a doorway first. Select **Point Cloud → PLY** with RGB if possible, or plain XYZ. Confirm units and the up axis. The first two options are based on their published export capabilities. Check your actual file before committing to a full scan.
2. **Sketch and measurements.** Mark the entrance, door swing and both ends of each reading. Measure width and depth at two different locations each. Save one pair for independent checks. Add the room height and measurement height.
3. **Pictures.** Shoot each wall and the details you want. Measure a fitting's centre from a named corner and the floor. A point cloud may show a flat wall where a socket sits. Without photos the viewer can still show a target with its evidence limitations.

The supplied builder models a rectangular room from sections and openings specified by the agent. The agent identifies fixtures, links photographs and handles other layouts. See [viewer inputs](references/viewer.md) and [modeling limits](#scope).

## Try it without scanning anything

Generate the standalone example from the included inputs. The result is the same page as [docs/room.html](docs/room.html).

```sh
git clone --branch v0.2.1 --depth 1 https://github.com/Bochyn/lidar-to-cad.git
cd lidar-to-cad
python3 scripts/viewer.py --demo
```

Open `room.html`. The demo reads only the fictional example. For a real room, you first review the survey and save your own decision.

## Inspect the steps behind the example

```sh
python3 scripts/review.py --demo
```

![A synthetic studio plan overlaid with a blue point cloud. Selecting W2 shows a width of 4,781.9 mm against a 4,800 mm tape reading.](docs/preview.png)

1. Open `work/demo/review.html` in a browser. Fade the drawing. Does **E** match the door jamb? Click **W2** to locate the width near the window. It differs from the tape by about 18 mm. See **Proposed geometry** for the effect of using the width at the door for the entire room.
2. Try **Edit pairs** to correct a match. If something is wrong, add a note and choose **Request changes**. Pass `changes.json` to the agent and review the revised overlay.
3. When you agree, check both statements and choose **Save approval**. Give `approval.json` to your agent or place it in `work/demo/`. Use the actual downloaded file.
4. Build the measured room. The script refuses changed inputs and existing output folders.

```sh
python3 scripts/build.py work/demo work/demo/approval.json
```

Open the interactive room with all six details. The optional JSON output also includes the boxes for the detailed CAD export.

```sh
python3 scripts/viewer.py work/demo --scene-out work/demo/model/detailed.json
```

Open `work/demo/room.html`. The viewer can also package a real case with photos and [your own inventory](references/viewer.md).

## Optional CAD files

Pick either export, or run both. For the Rhino file, use a Python environment with `rhino3dm` installed. For Blender, use Blender's command-line executable. See [setup and verification](references/export.md) for platform paths and a virtual environment.

```sh
python3 scripts/export_rhino.py work/demo/model/scene.json work/demo/model/room.3dm
```

```sh
blender --background --factory-startup --disable-autoexec --python-exit-code 1 --python scripts/export_blender.py -- work/demo/model/scene.json work/demo/model/room.blend
```

The commands above use the shell. Expect **10 independently selectable solids**, a door opening and a window opening. The wall pieces are on `Walls` and the floor is on `Slabs`. Each part keeps its own ID, evidence and review reference. The writers reopen the result and check geometry, units and attributes.

For **26 solids** including the fixture and trim boxes, use `detailed.json` in place of `scene.json` with new output names. The desk in the cloud is outside the modeled scope.

## Bring your own room

The person supplies the survey. The agent creates a working copy, finds the wall bands, prepares the measurements and proposes landmarks. For a manual run, put `scan.ply` or `scan.xyz` and `survey.json` in a new private folder outside this repo such as `../my-room/`. Add `plan.png` or `plan.jpg` and `measurements.csv` if available.

```sh
python3 scripts/cloud.py ../my-room/scan.ply
python3 scripts/review.py ../my-room
```

| Question | Guide |
| --- | --- |
| What should I measure while I'm there? | [Capture checklist](references/capture.md) |
| What does my agent need to prepare? | [Input files and coordinate conventions](references/case.md) · [Example settings](examples/room/survey.json) |
| Should I rescale the entire scan? | [Independent checks](references/measurement.md) · [Example CSV](examples/room/measurements.csv) |
| What about several rooms, sills, switches and outlets? | [Project-specific modeling](references/modeling.md) |
| How do I link my photos and add a new type of detail? | [Viewer and inventory](references/viewer.md) |
| How do I verify the delivered file? | [Rhino and Blender handoff](references/export.md) |

## Scope

**Reusable tools.** The review supports a horizontal slice, landmark registration, opposing wall patches and held-out scale checks. The room builder handles one axis-aligned rectangular interior with a floor and rectangular openings. It uses measured sections plus an explicit room recipe. The exporters support collections of axis-aligned solids.

**Agent work.** For an irregular or multi-room apartment, the skill guides the agent through the decisions and extra code required for that particular scan. Without a room recipe the build step writes a verified survey record only. Automatic recognition of arbitrary layouts and fixtures is outside the supplied scripts.

**Your decision.** A drawing can line up beautifully while a wall measurement is wrong. Approval records your interpretation of the supplied evidence. Verify critical clearances and fabrication dimensions on site. The example's 35 mm threshold only applies to its drawing landmarks.

**Privacy.** This repository contains synthetic inputs only. Both HTML pages embed local survey data. The final viewer contains the selected photos. Keep it, decisions and derived models private. Check how your agent handles files before giving it access. The helpers themselves work offline once their dependencies are installed.

Run the portable tests with `python3 -m unittest discover -s tests`.

Created by [Mateusz Bochyński](https://mateuszbochynski.com) · [MIT License](LICENSE)
