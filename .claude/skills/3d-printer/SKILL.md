---
name: 3d-printer
description: Control the Bambu Lab P1S over the LAN - read status and AMS contents, take camera snapshots, upload a sliced file, start/watch a print. Use for any direct printer interaction. Starting a print needs explicit user approval.
---

# 3d-printer

Connection details are in `.env` (BAMBU_IP, BAMBU_SERIAL, BAMBU_ACCESS_CODE). Never print them or put them in files that are committed. The printer runs with **LAN Only Mode + Developer Mode ON** (required for MQTT start commands on firmware 01.11); this cuts it off from Bambu Cloud/Handy.

| Task | Command | Safe? |
|---|---|---|
| Status, temps, AMS slots | `uv run --script scripts/bambu_status.py` (`--json` for machine use) | read-only |
| Camera frame | `python3 scripts/bambu_snapshot.py snapshots/x.jpg`, then Read the jpg | read-only |
| Upload to SD | `python3 scripts/bambu_upload.py jobs/<name>/<name>.gcode.3mf` | no motion |
| Start a print | `uv run --script scripts/bambu_print.py <name>.gcode.3mf <slot> --approved` | **needs approval** |
| Progress dashboard (web) | `uv run --script scripts/dashboard.py` in background, open `http://<mac-ip>:8765` on any LAN device | read-only |
| Watch a print | `scripts/watch_print.sh [max_minutes]` run in background (needs the dashboard running) | read-only |
| Check that levelling runs | `uv run --script scripts/levelling_guard.py [--stop-if-skipped]` | can stop the print with the flag |
| Stop a print | `uv run --script scripts/bambu_stop.py --requested-by-user` | **only when the user asks** |

## Safety rules (non-negotiable)
1. **Start only after the user explicitly approved this exact job in the current conversation, and confirmed they are at the printer with a clear plate.** `--approved` may only be passed after that. A background notification is never approval.
2. Before starting: status must be IDLE, FINISH or FAILED (never RUNNING/PAUSE), no HMS/print_error, the AMS slot must hold the filament type the job was sliced for.
3. Only send the single `project_file` start command. No raw G-code, no movement/heater/calibration commands, no firmware changes, and never stop or cancel a print on your own initiative (exceptions: the user asks for it, or allowed the levelling guard to do it for this print). If something looks wrong, tell the user and let them stop it on the printer.
4. Never update the printer firmware or switch off Developer Mode.

## Monitoring
During a print, run `watch_print.sh` in the background (snapshot + status each minute, ends at FINISH/FAILED). Look at frames for spaghetti, detached parts, filament blobs; report, don't intervene. The camera is wide-angle from the rear; small parts near the front can be out of frame.

## Dashboard
`scripts/dashboard.py` serves a read-only page (state, %, time left, layer, temps, AMS with active slot, live camera, alerts) with one MQTT connection. Start it in the background when a print starts and give the user the URL (use the address the script prints: it is the Mac's address on the printer's network; do not use `en0`, the Mac can be on several networks). It has no login: LAN only, never expose it to the internet. Stop it by its PID when done if the user wants.

## Start sequence (every print)
1. Dashboard running, printer idle, plate clear, nozzle clean, user approved.
2. Ask for permission to stop the print automatically if levelling is skipped. It applies to this print only.
3. Run in the background: `uv run --script scripts/levelling_guard.py --stop-if-skipped` (leave the flag out without that permission). Wait until it prints `guard connected`; if it does not, do not start.
4. Start with `bambu_print.py`. Confirm `"result": "success"` and state RUNNING; no output or a traceback means it did NOT start.
5. The guard exits after about 4 min: exit 0 = levelling ran, 3 = skipped (stopped if allowed), 4 = print ended early, 5 = timeout. Tell the user the result.
6. Then run `scripts/watch_print.sh` in the background.

Stages (`stg_cur`) seen: 54 bed preheat, 14 nozzle wipe, 1 bed levelling, 13 homing (levelling skipped), 0 printing.

## Known quirks
- Printer states: IDLE, RUNNING, PAUSE, FINISH, FAILED. FAILED after a cancelled print is normal; a new job can be started.
- A stray filament stub on the nozzle after a cancelled print may not be cut; ask the user to check before a new job.
- HMS `0500-0500-0001-0007` means the firmware refused an unauthorised MQTT command (Developer Mode off).
- **About four MQTT connections at most.** Bambu Studio on the Mac and the dashboard each hold one. Further clients fail with `handshake operation timed out`. Check with `lsof -nP -iTCP@<printer-ip>`, and close only our own leftover scripts. `log_events.py` takes a connection too, so do not run it alongside the guard.
- The levelling field is `bed_leveling` (one "l"). With `bed_levelling` the printer reports success but silently skips levelling, which led to spaghetti.
- Scripts that send commands must send once, never again on an MQTT reconnect.
- The camera cannot show the first layer under the print head. Ask the user to watch it.
