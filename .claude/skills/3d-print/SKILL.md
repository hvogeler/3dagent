---
name: 3d-print
description: End-to-end 3D printing workflow - design a model from a prompt, slice it, print it on the Bambu Lab P1S with AMS, and monitor it with the camera. Use when the user says things like "design and print X" or "print this".
---

# 3d-print (orchestrator)

Chains `3d-design` -> `3d-slice` -> `3d-printer`. Read those skills first; follow their rules. Two mandatory user checkpoints.

## Flow
1. **Printer check**: `uv run --script scripts/bambu_status.py --json`. Printer must be idle; note the AMS slots (type + colour). If unreachable, stop and report.
2. **Design** (skill `3d-design`) unless the user supplied a model. Show the preview and key dimensions.
3. **CHECKPOINT 1 - design**: ask the user to approve the design (or iterate). Do not slice before approval unless the user said to go ahead.
4. **Choose filament**: from the request (colour/material) matched against the live AMS slots. If ambiguous or no slot fits, ask. Never mix PETG and PLA in one job.
5. **Slice** (skill `3d-slice`). All checks must pass.
6. **CHECKPOINT 2 - print**: present the summary (object, size, slot + colour + type, infill, time, weight, plate) and ask whether to upload and start, **and** whether the user is at the printer with a clear plate and a clean nozzle, and whether you may stop the print if levelling is skipped. Wait for an explicit yes.
7. **Upload + start** (skill `3d-printer`): upload, re-check status is idle, then follow "Start sequence" in `3d-printer` (levelling guard first, then start with `--approved`). Confirm the state changes to RUNNING.
8. **Monitor**: start `scripts/dashboard.py` in the background and give the user the URL for live progress on their iPad/phone; `scripts/watch_print.sh` in background, review frames, tell the user when finished (or failed), and look at the last frame.
9. **Close the loop**: ask for measurements/quality feedback and note lessons in `specs/3d-print-agent-plan.md` when something non-obvious was learned.

## Defaults
P1S 0.4 nozzle, 0.20 mm Standard, 15% infill, Textured PEI plate, name jobs with a short slug (`jobs/<slug>/`).
