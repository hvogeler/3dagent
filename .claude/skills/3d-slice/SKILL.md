---
name: 3d-slice
description: Slice an STL/3MF for the Bambu Lab P1S with AMS using the Bambu Studio CLI, verify the G-code, and package a printable .gcode.3mf. Use after a model exists and before printing.
---

# 3d-slice

`scripts/slice.py` does everything: reads the real filament in the chosen AMS slot from the printer, maps its type to a Bambu Studio filament preset (`config/filaments.json`), fully merges the presets, slices, **verifies the G-code**, packages the `.gcode.3mf`.

```
uv run --script scripts/slice.py models/<name>/out/<name>.stl --name <name> --slot <1-4> [--infill 15] [--process "0.20mm Standard @BBL X1C"] [--bed "Textured PEI Plate"] [--filament-preset "<preset>"] [--set key=value]
```
Output goes to `jobs/<name>/` (`report.json`, the `.gcode.3mf`, the profiles used). Exit code 1 = a check failed; do **not** print, fix the cause.

## Hard-won rules
- The Bambu Studio CLI does **not** follow `inherits` or `include` in presets. A naive slice yields G-code with only `G28` as start routine (no AMS load, purge, wipe, bed levelling), generic slow speeds and a 200x200 bed. That is why presets are flattened by `scripts/flatten_profile.py` and why the checks exist. Never bypass them.
- The CLI writes only plain G-code; `scripts/package_gcode_3mf.py` builds the `.gcode.3mf` the printer starts.
- The user prints on the **Textured PEI Plate** (bed 60 C for PLA).
- **Brim:** for a small footprint (roughly under 150 mm2 `bottom_flat_area_mm2`) or a tall, narrow part add `--set brim_type=outer_only --set brim_width=5`. The cable clip (76 mm2) printed well with it.
- Print time includes about 6 min of start routine, whatever the part size.
- Slots are not fixed: always read them live. Mixing PETG and PLA in one job is not allowed.
- If `slice.py` says no preset exists for a filament type (e.g. PETG), ask the user which Bambu Studio preset to use, then add it to `config/filaments.json`.

## Report to the user
Estimated time, filament weight, slot/colour/type, infill, plate, and the checks result (all must be true). Mention any non-default setting.
