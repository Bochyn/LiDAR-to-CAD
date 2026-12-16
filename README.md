# <img src="docs/logo.png" width="40" height="40" align="top" alt=""> LiDAR to CAD

**Scan a room with your phone. Explore it in 3D.** Your AI agent builds a private page you can open in a browser. Compare the model with the scan and select a window, door or outlet to see its photo and measurements.

[Explore my apartment](https://mateuszbochynski.com/en/#lidar-demo) · [How I modeled it in Rhino](https://mateuszbochynski.com/en/blog/iphone-lidar-to-rhino-apartment-model) · [Wpis po polsku](https://mateuszbochynski.com/pl/blog/od-skanu-do-rhino)

## For people

### Try it without a scan

[Download the example room](https://github.com/Bochyn/lidar-to-cad/releases/download/v1.1.0/room.html) and open the HTML file in your browser. Drag to rotate. Choose **Overlay** and move the slider. Use the arrows to visit six details. The room and images are fictional.

![A window selected on the scan, with a matching image, opening dimensions and sill height.](docs/scan-review.png)

### Copy this into your agent

Use an AI agent that can open files and run Python on your computer. Paste the prompt below, or [download the skill](https://github.com/Bochyn/lidar-to-cad/releases/download/v1.1.0/lidar-to-cad.skill) if your agent accepts `.skill` files.

```text
Use https://github.com/Bochyn/lidar-to-cad at tag v1.1.0.
Read SKILL.md. Handle setup and guide me in my language.
Show my scan and proposed model in one private 3D page.
Check what I already gave you. If something is missing,
show me where and ask for one photo or measurement at a time.
Update the same page after each reply. Keep the originals.
Ask before sharing files or exporting the final model.
```

**Starting with an iPhone that has LiDAR?** Try [Modelar](https://apps.apple.com/app/id1572844190). Scan a doorway and one corner first. Export **Point Cloud → PLY** in color. Let the agent check it before you scan the rest. Take a wide photo of each wall.

**Already have a scan?** Give the agent your PLY or XYZ point cloud and tell it what to find. A sketch, photos and tape measurements help. If a desk hides the windowsill, the agent can point to that wall and ask for a side view. Send the photo in chat and refresh the same page.

### Explore more than one room

[Download the two-room example](https://github.com/Bochyn/lidar-to-cad/releases/download/v1.1.0/home.html). Switch rooms to see their floor area and volume. Choose **Download 3D** for a GLB or **3DM** for Rhino.

![Two rooms with a shared doorway, separate downloads and combined floor area and volume.](docs/viewer.png)

The tool can fit a rectangular room automatically. For a connected apartment, your agent traces shared walls on the scan. Angled walls may need custom modeling. Until a model is available, you can download a sample of the points. After you confirm the layout, ask for a Rhino, Blender or basic IFC4 file.

**Check critical dimensions on site with a tape or laser before ordering or cutting.** The page works offline and contains scan data and any attached photos. Keep it private. Check which files your agent can send to its cloud provider.

### How close is a wall to the scan?

In the [fictional wall check](https://github.com/Bochyn/lidar-to-cad/releases/download/v1.1.0/review.html), the east wall has **100% coverage**. Open **Plan and measurements**. White dots mark 77 of 154 patches where the median distance to the model exceeds the example limit of 10 mm. The largest local median is **19.8 mm**, about 2.2 m along the wall.

Ask your agent to show the worst patch on each wall. The review measures perpendicular distances in patches usually up to 250 × 250 mm. You choose the limit. One patch over it triggers a warning. Missing patches leave the result inconclusive unless a measured patch already exceeds the limit. Without a limit, you see distances without a pass or fail.

The tool looks for points within 60 mm of each face. Furniture can look like a wall, and larger offsets can fall outside that band. Check critical spans independently. [How the wall check works](references/quality.md#wall-fit)

[Download the full kit with the field guide (ZIP)](https://github.com/Bochyn/lidar-to-cad/releases/download/v1.1.0/lidar-to-cad-1.1.0.zip) · [Mateusz Bochyński](https://mateuszbochynski.com) · [LinkedIn](https://www.linkedin.com/in/mateusz-bochy%C5%84ski/) · [X](https://x.com/M8Mateusz) · [Instagram](https://www.instagram.com/bochyn/) · [MIT License](LICENSE)

## For agents

Read [SKILL.md](SKILL.md) first. The first view needs only Python 3.10+ and its standard library. Work on copies in a private folder outside the repository. Keep the original scan and the selected release intact.

1. **Inspect the inputs.** [Guide a new capture](references/capture.md) or [check existing files](references/case.md). Confirm units and the up axis. Follow the [first-room guide](references/first-room.md) to show the actual scan in `review.html`. Use `--home` for several connected rooms.
2. **Lead each update.** [Assess coverage](references/quality.md), [check independent measurements](references/measurement.md), [trace the layout](references/modeling.md) and [link detail photos](references/viewer.md). Resolve what you can. Ask for one specific piece of evidence in chat, explain why and refresh the same view.
3. **Deliver the agreed model.** Once the person has seen the current layout and wants the final files, run `python3 scripts/room_tool.py update "CASE" --request-confirmation`. Wait for their saved confirmation. [Export and reopen](references/export.md) the approved model. Report unresolved measurements.

For [wall fit](references/quality.md#wall-fit), use `--wall-tolerance-mm` at intake or set `wall_tolerance_mm` in the survey only for an agreed limit between 0 and 60 mm, exclusive. Keep `--tolerance-mm` for independent scan-to-tape checks. To refresh an existing case, preserve a copy and run `python3 scripts/room_tool.py update "CASE"`.

Run `python3 -m unittest discover -s tests` for the portable checks. To try the workflow without private data, use the [fictional room](examples/room/generate.py) and [connected rooms](examples/home/generate.py).

### Optional Docker runtime

The [GitHub package](https://github.com/users/Bochyn/packages/container/package/lidar-to-cad) includes Python and the released skill for Linux on AMD64 and ARM64. On macOS or Linux with Docker, this writes the fictional room to `lidar-example/room.html`.

```sh
mkdir lidar-example
docker run --rm --network none --read-only --tmpfs /tmp \
  --user "$(id -u):$(id -g)" -v "$PWD/lidar-example:/out" \
  ghcr.io/bochyn/lidar-to-cad:1.1.0 scripts/viewer.py --demo --out /out/room.html
```

Open the file on the host. For a real scan, mount only its input folder read-only and a separate private output folder for the case. Pass the Python script and arguments after the image name. Optional CAD tools stay on the host.
