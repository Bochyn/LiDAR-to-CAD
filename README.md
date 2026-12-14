# <img src="docs/logo.png" width="40" height="40" align="top" alt=""> LiDAR to CAD

**See your scan in 3D from the first review. Refine the room with your agent, one photo or measurement at a time.**

[Download the example and field guide (ZIP)](https://github.com/Bochyn/lidar-to-cad/archive/refs/tags/v0.5.0.zip) · [Copy the prompt](#copy-this-into-your-agent) · [What to capture](references/capture.md)

Unzip the folder. Open `docs/review.html` to inspect the scan and `docs/room.html` in a desktop browser. Press **←** and **→** to move between the window, sill, outlets, door and switch. Select **Outlet** to see two plates. Pick **G01**, try **Close-up**, then drag the slider from the model to the original points. Both layers share the same camera. Each of the two views shows the same plate. All demo images are rendered.

![The interactive room viewer with a selected window, 3D cutaway, reference render and dimensions.](docs/viewer.png)

I built this workflow while surveying an apartment with an iPhone, a tape measure and an AI coding agent. I wanted to click any fitting in my model and get back to the photo and measurement I used to place it.

This repository contains the MIT-licensed skill, local tools and a **fictional room** with rendered reference images. Python 3.10+ and a browser are enough to generate and use the viewer. Optional exports include Blender, Rhino and a simple IFC4 coordination model. There is no hosted service, telemetry or API key in the tools. Your scanning app and coding agent are your choice.

## Copy this into your agent

Use a coding agent that can run Python and read local files. Give it a new private folder **outside the repository**. Your agent prepares the files and runs the commands.

```text
Clone https://github.com/Bochyn/lidar-to-cad.git at v0.5.0 into a
new folder and follow SKILL.md. Help me scan one room in my language.
Keep my originals and work locally. Ask before sharing any files.

If I have no scan, guide my walk, export and photos before I start.
Otherwise inspect my files now. Ask what I want to find. Use
scripts/room_tool.py to show the 3D scan and proposed walls in
review.html first. Ask for one useful photo, measurement or correction.
After each reply update that same view and show what changed.
Keep gaps visible. Wait for my approval before making room.html
or exporting the final model.
```

Already cloned? Point your agent at [SKILL.md](SKILL.md). Keep this folder together for tools that discover skills by directory. Start with the available evidence. Your agent can write the additional code for an unusual room.

## Work on the same room together

Open **`review.html` first**. Drag to orbit. Switch between **Point cloud**, **Overlay** and **Model** or move the slider. The camera stays in place. If there is too little evidence for walls, the page starts with points alone.

Your agent might ask for the wall with the window. Send a wide photo. Reopen the same file when your agent updates it. The review number, new image and next question appear beside the scan. Use the photo caption to face that wall. A photo can identify a switch. Two offsets can put it on the wall. Once it has a position, select its marker and compare it with the original points.

Use **Plan & checks** for the measured sketch and differences. **Request a change** lets you write a correction. Send the downloaded file to your agent, or just describe the issue in chat. You decide when to approve the proposed geometry.

## How good is my scan?

Try `docs/review.html` from the ZIP without installing anything. For your own room, your agent opens the generated `review.html` with you before building. Pick a surface under **Surface coverage**. The green line locates it on the plan. Blue cells show where the cloud supports that face. Grey areas may be a wardrobe, a recess or a missed patch. Ask the agent to check another cut and the photos before going back.

Three questions matter.

- **Can we trace this wall?** Check each surface and opening. Points along the edges alone can make a missing ceiling look plausible.
- **How close are the dimensions?** In the fictional example every eligible cell has support, yet the scan is **18.1 mm narrower** than the tape by the window. Your agent compares independent readings and flags the worst difference against your stated limit. With no checks the scale stays unverified. A reading at the wrong station or with too few opposing points can be inconclusive, even if the difference looks small.
- **Can we place this item?** A photo may identify an outlet while its height remains unknown. Your agent keeps it on the list until there is evidence for its location.

The [quality guide](references/quality.md) explains the calculation and how to act on gaps. The indicators help plan the next measurement. They cannot certify the room.

## What to bring back

Open `docs/field-guide.html` from the [unzipped kit](https://github.com/Bochyn/lidar-to-cad/archive/refs/tags/v0.5.0.zip) in a browser. Check a sample export, record your readings and save a personal prompt and CSV before closing the page. The form keeps your input in memory only.

1. **One cloud.** On a LiDAR iPhone try [Modelar](https://apps.apple.com/app/id1572844190). Choose **Point Cloud → PLY** with colour, **Z up** and metres if available. Save the settings. Already have a Y-up scan? Give your agent that file and its axis. A single capture is enough to start. [Other apps and exports](references/capture.md#start-on-the-phone).
2. **A slow walk.** For a new scan, check a corner and the doorway first. Sweep from floor to ceiling with overlapping views. Lower the phone to look under sills and desks. Return to the entrance and check for gaps.
3. **Pictures.** Take one photo of each whole wall and one close-up of each detail. A wide shot can distinguish two identical outlets. Measure each centre from a named corner and the finished floor.
4. **Sketch and measurements.** Mark the entrance, door swing and both ends of each reading. Measure width and depth at two different locations each. Save one pair for independent checks. Add the room height and measurement height.

For one room the builder uses opposing surfaces and openings specified by the agent. For steps or returns in plan the agent can trace the walls and slab as separate boxes for your review. The agent identifies fixtures, links photographs and handles other layouts. See [viewer inputs](references/viewer.md) and [modeling limits](#scope).

## Try it without scanning anything

Generate the standalone example from the included inputs. The result is the same page as [docs/room.html](docs/room.html).

```sh
git clone --branch v0.5.0 --depth 1 https://github.com/Bochyn/lidar-to-cad.git
cd lidar-to-cad
python3 scripts/viewer.py --demo
```

Open `room.html`. The demo reads only the fictional example. For a real room, you first review the survey and save your own decision.

## Inspect the steps behind the example

```sh
python3 scripts/review.py --demo
```

![Fictional studio with a plan overlay and a coverage map. The south wall shows a doorway. Tape check W2 differs by −18.1 mm.](docs/scan-review.png)

1. Open `work/demo/review.html` in a browser. Select **South** under **Surface coverage** to see the door opening. Fade the drawing. Does **E** match the door jamb? Click **W2** to locate the width near the window. It differs from the tape by about 18 mm. See **Proposed geometry** for the effect of using the width at the door for the entire room.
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

Choose the exports you need. For [IFC4](references/export.md#simple-ifc4), use a Python environment with IfcOpenShell. For the Rhino file, use a Python environment with `rhino3dm` installed. For Blender, use Blender's command-line executable. See [setup and verification](references/export.md) for platform paths and a virtual environment.

```sh
python3 scripts/export_rhino.py work/demo/model/scene.json work/demo/model/room.3dm
```

```sh
blender --background --factory-startup --disable-autoexec --python-exit-code 1 --python scripts/export_blender.py -- work/demo/model/scene.json work/demo/model/room.blend
```

The commands above use the shell. Expect **10 independently selectable solids**, a door opening and a window opening. The wall pieces are on `Walls` and the floor is on `Slabs`. Each part keeps its own ID, evidence and review reference. The writers reopen the result and check geometry, units and attributes.

For **26 solids** including the fixture and trim boxes, use `detailed.json` in place of `scene.json` with new output names. The desk in the cloud is outside the modeled scope.

## Bring your own room

**You bring the files. Your agent runs the commands.** A scan without photos or tape readings is enough for a first look. Name the details you want. Examples include an outlet beside a bed, a duct or a stain on plaster. Your agent should locate each one with evidence or tell you what would establish its position. Unknown locations stay off the map.

For a new single-room scan in metres with Z up, the agent can start with one command. Replace the filename, units, axis and requested categories with the actual inputs.

```sh
python3 scripts/room_tool.py start ../Bedroom.PLY ../my-room --units m --up z --want Door --want Outlet --want Radiator
```

After a photo or correction, use [the agent commands](references/first-room.md#update-one-review). They return JSON with the current path, revision, warnings and one next step. Any coding agent with Python and local file access can run them. The file is offline. Refresh it after each update.

Open the resulting review locally. The script proposes an orientation, a cut height and, where opposing patches support it, a rectangular shell. The agent checks the faces, adds openings, photos and measurements and updates the review. Check the entrance and the proposed spans. Use **Request changes** for a mismatch. Only you should choose **Save approval**.

After you return the downloaded decision, the agent can build the reviewed layout, your page and the detailed export scene at once.

```sh
python3 scripts/viewer.py ../my-room --approval ../approval.json
```

Open `room.html` inside `my-room`. Use `my-room/model/detailed.json` for [all three exports](references/export.md). When the room has a recess, ask to see the [traced layout](references/modeling.md#trace-a-stepped-outline) before you agree. To help with an uncertain location, choose **Point cloud**, tap the surface, then rotate the room to check it. Send the XYZ reading and a label to the agent. See the [walkthrough](references/first-room.md) for missing evidence, corrections and repeat runs.

### Existing case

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
| How do I verify the delivered file? | [Rhino, Blender and IFC handoff](references/export.md) |

## Scope

**Reusable tools.** The review supports a horizontal slice, landmark registration, opposing wall patches and held-out scale checks. The room builder handles one axis-aligned rectangular interior with a floor and rectangular openings. It uses measured sections plus an explicit room recipe. A second path accepts a traced set of orthogonal walls and slabs. You can check the cut through these solids before the build. The exporters support collections of axis-aligned solids.

**Agent work.** For an irregular or multi-room apartment, the skill guides the agent through the decisions and extra code required for that particular scan. With neither `room` nor `layout` the build step writes a verified survey record only. Automatic recognition of arbitrary layouts and fixtures is outside the supplied scripts.

**Your decision.** A drawing can line up beautifully while a wall measurement is wrong. Approval records your interpretation of the supplied evidence. Verify critical clearances and fabrication dimensions on site. The example's 35 mm threshold only applies to its drawing landmarks.

**Privacy.** This repository contains synthetic inputs only. Both HTML pages embed local survey data. The review embeds sampled 3D points, wall views and linked photos. The final viewer contains the selected detail photos. Keep it, decisions and derived models private. Check how your agent handles files before giving it access. The helpers themselves work offline once their dependencies are installed.

Run the portable tests with `python3 -m unittest discover -s tests`.

Created by [Mateusz Bochyński](https://mateuszbochynski.com) · [MIT License](LICENSE)
