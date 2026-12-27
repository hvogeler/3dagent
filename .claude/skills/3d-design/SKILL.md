---
name: 3d-design
description: Design a 3D-printable part as parametric build123d code, validate the mesh (watertight, fits the P1S build volume) and render a preview image. Use when the user asks to design, model, modify or resize a physical object for 3D printing.
---

# 3d-design

Turns a request into `models/<name>/model.py` (parametric build123d), exports `models/<name>/out/<name>.stl` (+ `.3mf`), and validates it.

## Steps
1. **Clarify only what matters**: real dimensions, what it mates with, load/strength, material (PLA or PETG, see the AMS), tolerances. If the user gave enough, don't ask.
2. **Write `models/<name>/model.py`** as a uv script (copy the header of `models/test_cube/model.py`): all dimensions as named constants at the top, one solid, built so the largest flat face lies on Z=0 (`Align.MIN` in Z) and no support is needed if possible. Export STL and 3MF into `models/<name>/out/`.
3. **Print-aware rules**: min wall 1.2 mm (0.4 nozzle), min feature 0.8 mm, overhangs <= 45 deg, bridges <= 30 mm, add 0.2-0.3 mm clearance per side for mating parts, avoid >250 mm in Z. Build volume 256 x 256 x 250 mm.
4. **Run** `uv run --script models/<name>/model.py`, then validate and preview:
   `uv run --script scripts/preview.py models/<name>/out/<name>.stl models/<name>/out/preview.png`
   Exit code 1 means not watertight or too big. Fix the model, do not slice around it.
5. **Look at `preview.png`** with the Read tool and check it against the request. Report size (mm), volume and first-layer contact area (`bottom_flat_area_mm2`) to the user.

## Notes
- Measured accuracy of this printer (test cube): XY -0.03 to -0.06 mm, Z +0.15 mm. Account for that in tight fits.
- Never slice or print from this skill; hand off to `3d-slice`.
