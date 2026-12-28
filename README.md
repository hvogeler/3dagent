# 3dagent

[Claude Code](https://claude.com/claude-code) skills that design, slice and print 3D models on a **Bambu Lab P1S (+ AMS)** over the LAN.

You describe a part ("a clip for a 6 mm cable"), and the agent designs it as parametric code, renders a preview, slices it, and, only after you approve, uploads and starts the print and watches it with the printer camera.

> **Unofficial project.** Not affiliated with, endorsed by or supported by Bambu Lab. "Bambu Lab", "Bambu Studio" and "P1S" are trademarks of their respective owners.

## ⚠️ Safety and disclaimer

This software can **start a physical machine that heats to 300 °C and moves at speed**. Use it at your own risk, as stated in the [license](LICENSE).

- The agent is instructed to **never start a print without your explicit approval for that exact job** (see `.claude/skills/3d-printer/SKILL.md`). `scripts/bambu_print.py` refuses to run without `--approved`.
- Before approving, make sure you are at the printer, the plate is clear, and the nozzle is clean.
- Never leave a print unattended on the strength of this tooling. Review the G-code checks and camera frames yourself.
- Printing over the LAN needs **LAN Only Mode + Developer Mode** on recent firmware, which disconnects the printer from Bambu Cloud. Understand that trade-off first.

## Skills

| Skill | Purpose |
|---|---|
| `3d-print` | Orchestrator: design → slice → print → monitor, with two mandatory user checkpoints |
| `3d-design` | Parametric [build123d](https://github.com/gumyr/build123d) model, mesh validation (watertight, fits build volume), preview render |
| `3d-slice` | Headless Bambu Studio CLI slicing, G-code verification, packaging to `.gcode.3mf` |
| `3d-printer` | Status, AMS contents, camera snapshots, upload (FTPS), start/stop (MQTT) |

They live in `.claude/skills/` and load automatically when you run Claude Code in this directory.

## Requirements

- Bambu Lab P1S with AMS on the same LAN as your computer (developed on macOS)
- [Bambu Studio](https://bambulab.com/en/download/studio) (CLI is used for slicing; developed against 2.9.2)
- [`uv`](https://docs.astral.sh/uv/). Scripts are `uv run --script` with inline dependencies, so no virtualenv is needed.
- [Claude Code](https://claude.com/claude-code)

## Setup

1. Copy the template and fill in the values from the printer screen (Settings → WLAN / device info):
   ```sh
   cp .env.example .env
   ```
   ```
   BAMBU_IP=192.168.x.y
   BAMBU_SERIAL=...
   BAMBU_ACCESS_CODE=...
   ```
   `.env` is gitignored. **Never commit it.** The access code gives full control of your printer.
2. Map your AMS filament types to Bambu Studio filament presets in `config/filaments.json`.
3. Check the connection: `uv run --script scripts/bambu_status.py`
4. Start Claude Code in this directory and ask, e.g. *"design and print a cable clip"*.

## Layout

```
.claude/skills/   the four skills
scripts/          MQTT/FTPS/camera helpers, slicer wrapper, dashboard
models/           one folder per model (parametric source, photos, design notes)
config/           AMS type → filament preset mapping
specs/            plan, findings and decisions (non-obvious learnings)
```

Generated output (`jobs/`, `snapshots/`, `slice_out/`, `profiles/`, `models/**/out/`) is gitignored.

## Network exposure

`scripts/dashboard.py` is a read-only progress dashboard (it also serves the camera frame). It binds to `0.0.0.0:8765` by default and has **no authentication**. Run it only on a trusted LAN, never expose it to the internet, or pass `--host 127.0.0.1`.

## Models

`models/` contains the author's own parts, for example a replacement pivot for a wooden toy bridge (`brio_bruecke`, with reference photos). They are examples, not a curated library. `models/brio_bruecke/model/design/` is generated design-tool output and is not meant to be read by hand.

## License

[MIT](LICENSE)
