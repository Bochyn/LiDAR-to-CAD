# LiDAR to CAD

**Give your AI agent an interior scan. Check the floor plan together. Get an editable model in Rhino or Blender.**

I built this workflow while surveying an apartment with an iPhone, a tape measure and an AI coding agent. The question that kept coming up was simple. *Are we measuring the same wall, in the same place?*

Start with a PLY or XYZ point cloud. A marked-up plan helps, even if it is just a photo of a sketch. The agent prepares a local review, shows you where the dimensions disagree and waits for your decision before modeling.

![The synthetic PLY cloud and the same view reconstructed from the exported Rhino solids. Lintels and the panel under the window are highlighted in blue.](docs/room.png)

## Copy this into your agent

Use a coding agent that can read local files and run Python. Give it a private working folder. The agent can help prepare the inputs. You do not need to write JSON yourself.

```text
Read SKILL.md from https://github.com/Bochyn/lidar-to-cad and follow it.
If the repository isn't already available, clone it into a new local folder.
Use my local interior scan to build an editable model. Ask me which folder
to use and whether I want Rhino, Blender or both if I haven't said.

Keep my originals unchanged. Ask for a dimensioned sketch, tape or laser
readings and any detail photos. Start with what I have. Show me the plan
over the scan, or a scan-only section if I have no plan. Point out the
biggest mismatch and ask me to check the orientation and openings.

Wait for my review file before modeling. After approval, reuse the provided
tools and write any extra scripts my layout needs. Reopen the result and
give me the model, a measurement report and a short list of what to remeasure.
Keep my survey private. Never publish or upload it.
```

Already cloned? Point your agent at [SKILL.md](SKILL.md). For tools that discover skills by directory, keep the whole `lidar-to-cad` folder together. The scripts and references are part of the skill.

**Only have the scan?** Start there. Ask someone on site for a [few high-value measurements](references/capture.md) before relying on its dimensions.

## Try it without scanning anything

The example uses a fictional studio, a drawing and a generated cloud. Python 3.10+ and a modern browser are enough for the review. No account, API key or server.

```sh
git clone https://github.com/Bochyn/lidar-to-cad.git
cd lidar-to-cad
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

Pick either export, or run both. For the Rhino file, use a Python environment with `rhino3dm` installed. For Blender, use Blender's command-line executable. See [setup and verification](references/export.md) for platform paths and a virtual environment.

```sh
python3 scripts/export_rhino.py work/demo/model/scene.json work/demo/model/room.3dm
```

```sh
blender --background --factory-startup --disable-autoexec --python-exit-code 1 --python scripts/export_blender.py -- work/demo/model/scene.json work/demo/model/room.blend
```

Expect **10 independently selectable solids**, a door opening and a window opening. The wall pieces are on `Walls` and the floor is on `Slabs`. Each part keeps its own ID, evidence and review reference. The writers reopen the result and check geometry, units and attributes.

The drawing at the top uses the actual bounds of the ten reopened Rhino solids. The blue highlight is for the illustration. The desk in the cloud is outside the room-shell scope.

## Bring your own room

The person supplies the survey. The agent creates a working copy, finds the wall bands, prepares the measurements and proposes landmarks. For a manual run, put `scan.ply` or `scan.xyz` and `survey.json` in a new private folder such as `work/my-room/`. Add `plan.png` or `plan.jpg` and `measurements.csv` if available.

```sh
python3 scripts/cloud.py work/my-room/scan.ply
python3 scripts/review.py work/my-room
```

| Question | Guide |
| --- | --- |
| What should I measure while I'm there? | [Capture checklist](references/capture.md) |
| What does my agent need to prepare? | [Input files and coordinate conventions](references/case.md) · [Example settings](examples/room/survey.json) |
| Should I rescale the entire scan? | [Independent checks](references/measurement.md) · [Example CSV](examples/room/measurements.csv) |
| What about several rooms, sills, switches and outlets? | [Project-specific modeling](references/modeling.md) |
| How do I verify the delivered file? | [Rhino and Blender handoff](references/export.md) |

## Scope

**Reusable tools.** The review supports a horizontal slice, landmark registration, opposing wall patches and held-out scale checks. The room builder handles one axis-aligned rectangular interior with a floor and rectangular openings. It uses measured sections plus an explicit room recipe. The exporters support collections of axis-aligned solids.

**Agent work.** For an irregular or multi-room apartment, the skill guides the agent through the decisions and extra code required for that particular scan. Without a room recipe the build step writes a verified survey record only. Automatic recognition of arbitrary layouts and fixtures is outside the supplied scripts.

**Your decision.** A drawing can line up beautifully while a wall measurement is wrong. Approval records your interpretation of the supplied evidence. Verify critical clearances and fabrication dimensions on site. The example's 35 mm threshold only applies to its drawing landmarks.

**Privacy.** This repository contains synthetic inputs only. The review embeds local survey data. Keep it, decisions and derived models private. Check how your agent handles files before giving it access. The helpers themselves work offline once their dependencies are installed.

Run the portable tests with `python3 -m unittest discover -s tests`.

Created by [Mateusz Bochyński](https://mateuszbochynski.com) · [MIT License](LICENSE)
