# <img src="docs/logo.png" width="40" height="40" align="top" alt=""> LiDAR to CAD

**Scan a room with your phone. Explore it in 3D in your browser.** Your AI agent walks you through the scan, builds the model and asks for one missing detail at a time.

[Explore my apartment](https://mateuszbochynski.com/en/#lidar-demo) · [How I modeled it in Rhino](https://mateuszbochynski.com/en/blog/iphone-lidar-to-rhino-apartment-model) · [Wpis po polsku](https://mateuszbochynski.com/pl/blog/od-skanu-do-rhino)

## For people

Rotate the room. Slide between the scan and the model. Pick a window or an outlet to see its photo and measurements.

![The scan overlaid on a fictional room, with the selected window, its reference image and dimensions.](docs/scan-review.png)

### Copy this into your agent

Use a coding agent that can open files and run Python on your computer. You can start before you scan.

```text
Use https://github.com/Bochyn/lidar-to-cad and follow SKILL.md.
Help me see my home in 3D. Speak my language and guide me one step at a time.
Handle the files and show me the scan in my browser. Update that same view
as we go. Ask before sharing anything or making the final model.
```

- **At home?** On an iPhone with LiDAR, try [Modelar](https://apps.apple.com/app/id1572844190). Walk slowly through the doorway and around the room. Keep a photo of each wall. Export **Point Cloud → PLY** with color.
- **Already scanned?** Give your agent the folder containing your PLY or XYZ point cloud. Add any photos, a sketch or tape measurements you have. Tell it what to find.
- **Want to try it first?** [Download the examples](https://github.com/Bochyn/lidar-to-cad/archive/refs/heads/main.zip), unzip and open `docs/home.html`. Choose a room to see its floor area and volume. Use **Download 3D** for GLB or **3DM** for Rhino. Open `docs/room.html` to explore six details. Both examples are fictional.

![Two connected rooms with a shared doorway. Selecting the living room shows its dimensions, floor area and volume.](docs/viewer.png)

**Download 3D** saves a GLB of the proposed walls and modeled details. If only a scan is available, you can download the displayed points. After you confirm the layout, ask for a Rhino 3DM, Blender file or simple IFC4 model.

The first model fits a rectangular room. Your agent traces connected rooms and checks openings against your photos. Complex shapes may need custom work. Check critical sizes with a tape before ordering anything to fit.

The viewer works offline. Your agent may use a cloud service. Check what it can access and keep the HTML private because it contains scan data and may include photos.

## For agents

Read [SKILL.md](SKILL.md) before starting. Use Python 3.10+ and a private working folder outside this repo. Preserve the originals.

1. [Check the capture](references/capture.md) and [input files](references/case.md). Confirm units and the up axis. Follow the [first-room guide](references/first-room.md) to open the first 3D view.
2. [Assess coverage](references/quality.md), [check measurements](references/measurement.md) and [trace the layout](references/modeling.md). Ask for one useful correction at a time. Update the same view.
3. [Link photos to details](references/viewer.md) and wait for the person's confirmation. [Export and reopen](references/export.md) the approved model. Keep unresolved measurements visible.

Run `python3 -m unittest discover -s tests` for the portable checks.

Built by [Mateusz Bochyński](https://mateuszbochynski.com) · [LinkedIn](https://www.linkedin.com/in/mateusz-bochy%C5%84ski/) · [X](https://x.com/M8Mateusz) · [Instagram](https://www.instagram.com/bochyn/) · [MIT License](LICENSE)
