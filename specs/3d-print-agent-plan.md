# 3D Print Agent – Plan

Goal: prompt Claude Code with "design X" and have it design a 3D model, slice it, and print it on my 3D printer, implemented as one or more Claude Code skills.

Status: draft, requirements gathering. Last updated 2026-12-27.

## 1. Feasibility

Generally possible. Every pipeline stage is scriptable:

| Stage | Candidate tooling | Notes |
|---|---|---|
| Design | OpenSCAD, CadQuery, build123d (Python) | Parametric code is easy for an LLM to write and iterate on |
| Validate | trimesh / numpy-stl, slicer's own checks | Watertight, manifold, bounding box vs. build volume, min wall thickness |
| Preview | Render PNG (OpenSCAD `--render`, trimesh/pyrender, matplotlib) | Claude views images to self-check the design |
| Slice | PrusaSlicer CLI, OrcaSlicer CLI, CuraEngine | Needs printer/filament/process profiles |
| Send/Print | Moonraker, OctoPrint, PrusaLink, Bambu LAN/MQTT, SD card (manual) | Depends on printer, see open questions |
| Monitor | Printer status API, webcam snapshot | Detect failures, notify on completion |

Main risks: print quality (orientation, supports, tolerances), unattended physical safety (heaters, bed collisions, fire), and the design-to-printable gap (models that look right but fail to print).

## 2. Proposed pipeline (draft)

1. **Clarify**: ask for dimensions, purpose, material and tolerances when they are missing.
2. **Design**: write parametric source (kept in the repo, versioned), export STL/3MF.
3. **Validate and preview**: automatic checks plus rendered images.
4. **User checkpoint**: show the preview and key dimensions, get approval.
5. **Slice**: profile-based, produce G-code/3MF, report time, filament use and warnings.
6. **User checkpoint**: confirm before starting the print (at least initially).
7. **Print**: upload and start via the printer API.
8. **Monitor**: poll status, optional webcam check, report completion or failure.

## 3. Candidate skill breakdown (draft)

- `3d-design`: parametric modeling, validation, preview
- `3d-slice`: slicer CLI wrapper plus profile management
- `3d-printer`: printer control (status, upload, start, pause, cancel, temperatures, camera)
- `3d-print` (orchestrator): the end-to-end flow with checkpoints, calling the skills above

Open: one skill vs. several, and whether helper scripts or an MCP server are better than skill-bundled scripts.

## 4. Requirements

### Functional
- [ ] Generate a printable model from a natural-language prompt
- [ ] Iterate on the design from feedback ("make it 2 mm wider")
- [ ] Slice with correct printer/material profiles
- [ ] Start, monitor, pause and cancel prints
- [ ] Keep an artifact history (source, STL, G-code, settings) per job

### Safety
- [ ] Never start a print without explicit user approval (initially)
- [ ] Enforce build volume and temperature limits before sending
- [ ] Never send raw arbitrary G-code to the printer without review
- [ ] Define the behavior on failure or loss of connection

### Non-functional
- [ ] Runs locally on macOS
- [ ] Credentials/IPs kept out of the repo (env vars or a local config file)

## 5. Findings so far

Based on the answers so far (details marked "to verify" must be checked on the real setup):

- **Control path:** the P1S talks to third-party software over the LAN, not an OctoPrint-style HTTP API. The commonly used interface is MQTT over TLS (port 8883) for status and commands, and FTPS (port 990) for uploading files. Both need the printer IP, the serial number and the LAN access code. Recent Bambu firmware may require LAN Mode or Developer Mode for this; to verify on the actual firmware.
- **Print job format:** the printer starts jobs from a sliced `.gcode.3mf` file, so the slicer must output that format rather than plain G-code.
- **Slicing:** Bambu Studio has a command-line mode, so slicing can be scripted with the existing profiles exported as JSON. To verify that it works headless with 2.9.2.65 and AMS filament mapping. Fallback: OrcaSlicer CLI, which shares the Bambu profile format.
- **Design:** Fusion 360 is not usable for prompt-driven generation, so the design step moves to code CAD (CadQuery, build123d or OpenSCAD) that exports 3MF/STL. You can still open the result in Fusion or Bambu Studio to check it.
- **Camera:** the P1S has a built-in camera, so snapshots can be pulled for visual checks (first layer, spaghetti detection). The access method, likely a LAN video stream on the printer, is to verify.
- **Firmware:** 01.11.00.00 is available. Don't update before checking what it changes for LAN/third-party access; Bambu firmware has changed these rules before. To verify.
- **Profiles:** since your customizations are small, we can start from Bambu's built-in P1S profiles and use the Das Filament temperatures as overrides.
- **AMS:** slot contents are known (1 Orange PETG, 2 Grey PLA, 3 Black PLA, 4 White PLA). Mixed PETG/PLA matters: PETG needs different temperatures and bed settings, so a multi-color print mixing slot 1 with the PLA slots is not advisable. Filament-to-slot mapping must be explicit in the slice and the print command.

**Slicing findings (2026-12-27):**
- Bambu Studio 2.9.2.65 CLI works headless. It must be given the unmodified *system* machine and process JSON files; flattened or user-type machine/process files fail with "process not compatible with printer". A minimal process file with `inherits` plus `compatible_printers` works for overrides (e.g. 15% infill, textured plate).
- User filament presets need to be flattened first (`scripts/flatten_profile.py`) because the CLI rejects files without a `type`.
- The CLI writes only `plate_1.gcode`, not a `.gcode.3mf` (no export for STL/3MF input). `scripts/package_gcode_3mf.py` wraps the G-code into a minimal `.gcode.3mf`, modeled on a file Bambu Studio itself sent to this printer.
- Your plate is textured PEI (from your earlier sliced files). The default slice would have used the Cool Plate, so the plate type must be set explicitly.
- Test cube (15 mm, black PLA, 15% infill, 0.20 mm Standard): 776 s, 1.61 g, 215 °C nozzle, 60 °C bed. G-code max Z 15.4 mm.

**First print result and fix (2026-12-27):** the first print failed (filament slipped around on the first layer; no levelling, no purge line). Cause: the Bambu Studio CLI does not follow `inherits` chains or `include` templates. The sliced G-code had only `G28` as start routine, generic 60 mm/s speeds, no pressure advance and a 200x200 bed. Fix: `scripts/flatten_profile.py` now fully merges machine, process and filament presets (inherits + include, `from=system`); with those the G-code contains the real P1S start routine (AMS load, purge, nozzle wipe, bed levelling, nozzle load line, textured-plate Z trim) and the correct 256x256 bed. Lesson: always check the generated G-code header/start section before printing (a check should become part of the slice skill).

**Second print (2026-12-27): success.** The 15 mm test cube printed in black PLA (slot 3) with the fully flattened profiles. Measured by the user: 14.97 x 14.94 x 15.15 mm (-0.03 / -0.06 / +0.15 mm). Start sequence anomalies seen: old filament stub on the nozzle (leftover from the cancelled first attempt), no visible bed levelling, a transient HMS 0300-xxxx alert (exact code not captured). To check whether these repeat on a clean job.

## 6. Open questions

Fill in the answers inline; Claude will update this as we go.

| # | Question | Answer |
|---|---|---|
| 1 | Printer make and model? | Bambu Lab **P1S** (correction: earlier assumed P1P) with AMS (1). |
| 2 | Firmware (Klipper, Marlin, stock Bambu, Prusa, ...)? | Stock Bambu firmware 01.10.00.00 installed, 01.11.00.00 offered as update. AMS firmware 01.00.06.83 (latest) |
| 3 | How does the printer connect (Wi-Fi/LAN, OctoPrint, USB, SD only)? Is there an API or web UI? | Wi-Fi/LAN. No OctoPrint. Whether LAN Mode or Developer Mode is enabled is _TBD_ |
| 4 | Is the printer on the same network as this Mac? | Same Wi-Fi/LAN (to be confirmed by a connectivity test) |
| 5 | Build volume and nozzle size? Multi-material or AMS? | AMS with 4 slots. P1S build volume is 256x256x256 mm. Nozzle size _TBD_ (0.4 mm assumed) |
| 6 | Filaments you use (PLA, PETG, ...)? | Das Filament. AMS slots left to right: 1 Orange PETG, 2 Grey PLA, 3 Black PLA, 4 White PLA |
| 7 | Preferred slicer, and do you already have profiles? | Bambu Studio 2.9.2.65 with existing filament profiles |
| 8 | Preferred CAD approach (OpenSCAD, CadQuery, build123d, no preference)? | Currently Fusion 360 manually, saved as 3MF. Decision: Claude chooses; build123d (Python, exports 3MF/STL) |
| 9 | Is there a webcam on the printer? | _TBD_ |
| 10 | Typical objects (functional parts, enclosures, mechanical fits, decorative)? | _TBD_ |
| 11 | Approval level: confirm every print, or allow autonomous printing in some cases? | _TBD_ |
| 12 | Printer supervised while printing, or unattended? | _TBD_ |
| 13 | Is the printer bed cleared/loaded manually, or any automation? | _TBD_ |
| 14 | Notifications on completion/failure (push, Slack, none)? | _TBD_ |
| 16 | Is a camera available? | Yes (the P1S has a built-in camera) |
| 17 | Printer firmware version, and is LAN Mode / Developer Mode enabled? | Firmware known (see 2). "LAN Only Mode" is OFF (printer also uses the cloud). IP <printer-ip>. Access code is stored in the local `.env`, not in this file. From the Mac, MQTT port 8883 and FTPS port 990 are reachable; camera port 322 (RTSP) is closed, so the P1S camera likely uses a different stream (to verify). **Verified 2026-12-27:** with LAN Only Mode off and firmware 01.10, the access code works for MQTT; `scripts/bambu_status.py` reads state, temperatures and AMS contents. Developer Mode not needed for read-only status. **FTPS upload verified** (port 990, user `bblp`, file lands in the SD card root; test file uploaded and deleted). **Print-start test (firmware 01.11, 2026-12-27): rejected.** `project_file` over MQTT returned err_code 84033543 (0x05024007) and the printer raised HMS attr 83887360 / code 65543 (0500-0500-0001-0007); nothing started. Likely cause: the firmware's authorization control refuses unsigned MQTT commands unless LAN Only Mode + Developer Mode is on (to verify). **Confirmed 2026-12-27: after the user enabled LAN Only Mode + Developer Mode, the same command returned `result: success` and the printer went to RUNNING and began heating** (`scripts/bambu_print.py`). Trade-off: the printer is now cut off from Bambu Cloud The uploaded `test_cube.gcode.3mf` remains on the SD card root. **After the user updated to firmware 01.11.00.00 (2026-12-27): MQTT status and FTPS listing still work.** Camera: **verified 2026-12-27** — `scripts/bambu_snapshot.py` grabs a JPEG frame over TLS port 6000 with the same access code (read-only). Wide-angle view; the toolhead and part of the plate are visible, a small part may be out of frame |
| 18 | Which filament is in which AMS slot, and how should Claude choose a slot (fixed mapping, or ask)? | Slots known (see 6). Slot selection: Claude reads the loaded filaments from the AMS status, picks by material/color from the prompt, and asks if ambiguous (proposed, to confirm) |
| 19 | Are your Bambu Studio printer and process profiles also customized, or only the filament profiles? Are they exportable? | Mostly filament profiles with slightly adjusted temperatures; Bambu defaults per filament type would likely work too. Export to JSON still _TBD_ |
| 15 | Should the skills live in this project (`.claude/skills`) or globally in `~/.agents/skills`? | _TBD_ |

## 7. Decisions log

| Date | Decision | Reason |
|---|---|---|
| 2026-12-27 | Start with a written plan before building | Printer details decide the architecture |
| 2026-12-27 | Target printer is a Bambu Lab P1S + AMS, controlled over LAN | Printer on the same Wi-Fi/LAN, no OctoPrint |
| 2026-12-27 | Use build123d for code-based CAD | Python, exports 3MF/STL, delegated to Claude's choice |
| 2026-12-27 | Slicing with Bambu Studio (CLI), reusing existing profiles | Existing filament profiles for Das Filament |

## 8. Implemented (2026-12-27)

Skills in `.claude/skills/`: `3d-print` (orchestrator with two user checkpoints), `3d-design`, `3d-slice`, `3d-printer`. Scripts in `scripts/`: `bambu_status.py`, `bambu_snapshot.py`, `bambu_upload.py`, `bambu_print.py` (refuses without `--approved`), `watch_print.sh`, `preview.py`, `slice.py` (with G-code checks), `flatten_profile.py`, `package_gcode_3mf.py`. Config: `config/filaments.json` (only PLA mapped; PETG preset still to choose), secrets in `.env` (template `.env.example`). Generated output (`jobs/`, `snapshots/`) is gitignored. Personal data (IP, serial) was scrubbed from this file.

**Progress dashboard (2026-12-27):** `scripts/dashboard.py`, read-only local web page on port 8765 (state, progress, ETA, layers, temps, AMS, camera, alerts) for iPad/phone in the LAN. PETG now maps to "Das Filament PETG Clear" (245 C nozzle, 75 C textured plate).

**Third print, cable clip (2026-12-27): failed, spaghetti, stopped at the user's request around layer 9+.** Stage log: 54 (bed preheat) -> 14 (nozzle wipe) -> 13 (homing) -> 0 (printing); stage 1 (bed levelling) never ran, so the printer's `g29_before_print_flag` was off although we sent `bed_levelling: true`. Probable cause: spelling. ha-bambulab and bambulabs_api send `bed_leveling` (one l). Bambu Studio's own binary and networking plugin also contain only `bed_leveling`. `bambu_print.py` now sends that, plus flow_cali and timelapse on, as in the user's saved Bambu Studio options; **Verified on the fourth print** (stage 54 -> 14 -> 1). Our start G-code matches a real Bambu Studio job for this printer line by line, except temperatures, AMS slot index, levelling area and progress markers. Contributing: small first-layer contact (76 mm2) and tall, narrow part. New: `scripts/log_events.py` (stage/HMS log), `scripts/bambu_stop.py` (only on user request).

**Fourth print, cable clip v2 (2026-12-27): levelling ran, user reports it looks good.** 10 mm wide, 5 mm brim, estimated 14 min, black PLA. The plate was cleaned with alcohol too, so levelling, brim and cleaning all changed at once. Open: the user counted about 12 levelling points and remembers about 4 from Bambu Studio; compare by capturing a job sent from Bambu Studio. Skills updated with the start sequence, levelling guard, connection limit and brim rule.

**Slicing learnings, bridge pivot part (2026-12-27):** (1) `enable_support=1` alone can yield no support at all while every `slice.py` check passes: the default `support_remove_small_overhang=1` drops small features such as 4 mm pins, and `support_threshold_angle=30` misses slopes of about 31 degrees. Always confirm `; FEATURE: Support` in the G-code. Used here: `support_type=normal(auto)`, `support_remove_small_overhang=0`, `support_threshold_angle=40`. (2) 100% infill fails with the default grid pattern; add `--set sparse_infill_pattern=zig-zag`.

**Fifth print, bridge pivot part (2026-12-27): success, user reports a perfect fit.** White PLA, 5 walls, 100% infill, supports as above, levelling verified by the guard, finished without errors. It was sliced for the Textured PEI Plate (60 C, Z offset -0.04 mm) but printed on the smooth PEI plate; the first layer stuck well. Ask which plate is mounted before slicing: `slice.py` assumes textured, and the profile uses 55 C on smooth PEI.

**Shorter start (2026-12-29):** the user found the start much slower than a manual Bambu Studio print. `bambu_print.py` now sends `flow_cali` and `vibration_cali` false; `bed_leveling` stays true. Suspected cause, not yet verified on a print. The `G29 A` command was already adaptive (object footprint only).

**Sixth print, test_cube2 (2026-12-29): success.** 15 mm open-top hollow box (3 mm walls/floor), white PLA (slot 4), 0.20 mm Standard, 15% infill, textured PEI plate, no brim (225 mm2 footprint). Est. 17.5 min, 2.14 g; actual ~19 min (10:57 -> 11:16), 75/75 layers, no errors, no HMS. Levelling ran (guard stages 54 -> 14 -> 1, verdict `levelled`). Startup also briefly reported stage codes 77 and 255, not in the known list (transient init stages?). Two quirks seen: (1) the dashboard `/api/status` served stale state right after start (previous job shown as FINISH with cold temps while the live printer was RUNNING the new job) — `bambu_status.py` (direct MQTT) is the source of truth; (2) the 15 mm cube was not visible in any camera frame (wide-angle from the rear, small part out of frame), so first-layer checks need the user's eyes at the printer. User measurements/feedback: pending.

## 9. Next steps

Done: status, camera, FTPS upload, print start (needs Developer Mode), slicing with G-code checks, packaging, skills.

1. Run the `3d-print` skill on a real object, from prompt to finished print, with the user at the printer.
2. Resolve the open start-sequence anomalies (bed levelling not visible, transient HMS 0300 alert) on a clean job; capture the exact HMS code.
3. Investigate the +0.15 mm Z error on the test cube.
4. Done: PETG preset chosen. Still to test with a real PETG print.
4b. Remote control of Claude Code from the iPad (user plans to switch to a personal account first).
5. Decide on git: init the repo, review for personal data, public or private.
