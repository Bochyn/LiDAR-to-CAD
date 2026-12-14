# <img src="docs/logo.png" width="40" height="40" align="top" alt=""> LiDAR to CAD

**See your home in 3D. Your agent guides you from the first scan to a room you can explore in a browser.**

Try it first. [Download the examples](https://github.com/Bochyn/lidar-to-cad/archive/refs/tags/v0.6.0.zip), unzip once and open **`docs/home.html`**. Switch between the living room and study, drag to rotate, then choose **Download model (.3dm)**. Everything in the example is fictional.

[Copy the prompt](#copy-this-into-your-agent) · [What to capture](references/capture.md)

In the same folder, open `docs/review.html` to inspect the scan and `docs/room.html` in a desktop browser. Press **←** and **→** to move between the window, sill, outlets, door and switch. Select **Outlet** to see two plates. Pick **G01**, try **Close-up**, then drag the slider from the model to the original points. Both layers share the same camera. Each of the two views shows the same plate. All demo images are rendered.

![The interactive room viewer with a selected window, 3D cutaway, reference render and dimensions.](docs/viewer.png)

I built this workflow while surveying an apartment with an iPhone, a tape measure and an AI coding agent. I wanted to click any fitting in my model and get back to the photo and measurement I used to place it.

This repository contains the MIT-licensed skill, local tools and a **fictional room** with rendered reference images. Python 3.10+ and a browser are enough to generate and use the viewer. Optional exports include Blender, Rhino and a simple IFC4 coordination model. There is no hosted service, telemetry or API key in the tools. Your scanning app and coding agent are your choice.

## Copy this into your agent

Choose a coding agent that can work with local files and run Python. Paste this message. You can start with just your phone or send a scan you already have.

```text
Use https://github.com/Bochyn/lidar-to-cad at v0.6.0 and follow SKILL.md.
Help me see my home in 3D. Speak my language, handle the files and
give me one step at a time. Start with what I have. Show me the scan
in my browser and update the same view as we go. Ask before sharing
anything. Wait for my approval before making the final model.
```

**What happens next?** If you have an iPhone with LiDAR, your agent can guide you in [Modelar](https://apps.apple.com/app/id1572844190). A photo of the wall may be enough to identify a missing window. Before asking you to walk around again, the agent checks the photos and scan. If you have already left, continue with what you have.

For a **whole apartment**, say which rooms connect. A single scan through the doorways helps the agent keep everything in one place. The agent traces the walls and adds room names. Separate scans need shared landmarks and checks to join them. You can explore rooms separately while that is unresolved.

For a **furniture idea**, give the agent the exact piece and where you want it. Ask for a separate arrangement. Verify tight spaces with a tape before buying.

Already cloned? Point your agent at [SKILL.md](SKILL.md). Keep this folder together for tools that discover skills by directory. Start with the available evidence. Your agent can write the additional code for an unusual room.

## Work on the same room together

Open **`review.html` first**. Drag to orbit. Switch between **Point cloud**, **Overlay** and **Model** or move the slider. The camera stays in place. If there is too little evidence for walls, the page starts with points alone.

Your agent might ask for the wall with the window. Send a wide photo. Reopen the same file when your agent updates it. The review number, new image and next question appear beside the scan. Use the photo caption to face that wall. A photo can identify a switch. Two offsets can put it on the wall. Once it has a position, select its marker and compare it with the original points.

Use **Plan & checks** for the measured sketch and differences. When ready, choose **Finish** and return the small confirmation file in chat. Ask for a 3DM download if you want to edit the model in Rhino. **Request a change** lets you write a correction. Send the downloaded file to your agent, or just describe the issue in chat. You decide when to approve the proposed geometry.

## How good is my scan?

Try `docs/review.html` from the ZIP without installing anything. For your own room, your agent opens the generated `review.html` with you before building. Open **Plan & checks**. Pick a surface under **Surface coverage**. The green line locates it on the plan. Blue cells show where the cloud supports that face. Grey areas may be a wardrobe, a recess or a missed patch. Ask the agent to check another cut and the photos before going back.

Three questions matter.

- **Can we trace this wall?** Check each surface and opening. Points along the edges alone can make a missing ceiling look plausible.
- **How close are the dimensions?** In the fictional example every eligible cell has support, yet the scan is **18.1 mm narrower** than the tape by the window. Your agent compares independent readings and flags the worst difference against your stated limit. With no checks the scale stays unverified. A reading at the wrong station or with too few opposing points can be inconclusive, even if the difference looks small.
- **Can we place this item?** A photo may identify an outlet while its height remains unknown. Your agent keeps it on the list until there is evidence for its location.

The [quality guide](references/quality.md) explains the calculation and how to act on gaps. The indicators help plan the next measurement. They cannot certify the room.

## What to bring back

Open `docs/field-guide.html` from the [unzipped kit](https://github.com/Bochyn/lidar-to-cad/archive/refs/tags/v0.6.0.zip) in a browser. Check a sample export, record your readings and save a personal prompt and CSV before closing the page. The form keeps your input in memory only.

1. **One cloud.** On a LiDAR iPhone try [Modelar](https://apps.apple.com/app/id1572844190). Choose **Point Cloud → PLY** with colour, **Z up** and metres if available. Save the settings. Already have a Y-up scan? Give your agent that file and its axis. A single capture is enough to start. [Other apps and exports](references/capture.md#start-on-the-phone).
2. **A slow walk.** For a new scan, check a corner and the doorway first. Sweep from floor to ceiling with overlapping views. Lower the phone to look under sills and desks. Return to the entrance and check for gaps.
3. **Pictures.** Take one photo of each whole wall and one close-up of each detail. A wide shot can distinguish two identical outlets. Measure each centre from a named corner and the finished floor.
4. **Sketch and measurements.** Mark the entrance, door swing and both ends of each reading. Measure width and depth at two different locations each. Save one pair for independent checks. Add the room height and measurement height.

For one room the builder uses opposing surfaces and openings specified by the agent. For steps or returns in plan the agent can trace the walls and slab as separate boxes for your review. The agent identifies fixtures, links photographs and handles other layouts. See [viewer inputs](references/viewer.md) and [modeling limits](#scope).

## Try it without scanning anything

Generate the standalone example from the included inputs. The result is the same page as [docs/room.html](docs/room.html).

```sh
git clone --branch v0.6.0 --depth 1 https://github.com/Bochyn/lidar-to-cad.git
cd lidar-to-cad
python3 scripts/viewer.py --demo
```

Open `room.html`. The demo reads only the fictional example. For a real room, you first review the survey and save your own decision.

To regenerate the two-room example with a checked download, run `python3 examples/home/generate.py new-home.html --with-3dm` using an interpreter with `rhino3dm`. The two rooms share one partition with an open passage. The rectangles in `spaces` control camera views. The walls come from the separate `layout` recipe.

## Inspect the steps behind the example

```sh
python3 scripts/review.py --demo
```

![Fictional studio with a plan overlay and a coverage map. The south wall shows a doorway. Tape check W2 differs by −18.1 mm.](docs/scan-review.png)

1. Open `work/demo/review.html` in a browser. Choose **Plan & checks**. Select **South** under **Surface coverage** to see the door opening. Fade the drawing. Does **E** match the door jamb? Click **W2** to locate the width near the window. It differs from the tape by about 18 mm. See **Proposed geometry** for the effect of using the width at the door for the entire room.
2. Try **Edit pairs** to correct a match. If something is wrong, add a note and choose **Save corrections**. Pass `changes.json` to the agent and review the revised overlay.
3. When you agree, choose **Finish**, check both statements and choose **Confirm and download**. Give `approval.json` to your agent or place it in `work/demo/`. Use the actual downloaded file.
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

The agent can include a verified Rhino download directly in the finished HTML with `viewer.py --with-3dm`. The agent needs `rhino3dm` for that step. The person downloading the file needs only a browser. The preview has no final download. Keep both versions private.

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

For a connected scan add `--home` and follow [the apartment procedure](references/first-room.md#several-rooms). For Polish use `--lang pl`. English is the default. The private `agent-views.png` gives your agent two plan cuts and, when a rectangular room fits, four wall views.

After a photo or correction, use [the agent commands](references/first-room.md#update-one-review). They return JSON with the current path, revision, warnings and one next step. Any coding agent with Python and local file access can run them. The file is offline. Refresh it after each update.

Open the resulting review locally. The script proposes an orientation, a cut height and, where opposing patches support it, a rectangular shell. The agent checks the faces, adds openings, photos and measurements and updates the review. Check the entrance and the proposed spans. Describe a mismatch in chat or use **Save corrections**. Only you should choose **Confirm and download**.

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
