#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.10"
# dependencies = ["build123d"]
# ///
"""15 x 15 x 15 mm open-top box: 3 mm walls and floor, hollow."""
from pathlib import Path
from build123d import Box, export_stl, Align, Mesher, Pos

SIZE = 15.0   # outer edge length, mm
WALL = 3.0   # wall and floor thickness, mm

outer = Box(SIZE, SIZE, SIZE, align=(Align.CENTER, Align.CENTER, Align.MIN))
# cavity: full-size box raised by WALL so the floor stays 3 mm and the top is open
cavity = Box(SIZE - 2 * WALL, SIZE - 2 * WALL, SIZE, align=(Align.CENTER, Align.CENTER, Align.MIN))
cavity = Pos(0, 0, WALL) * cavity  # spans Z = WALL .. SIZE+WALL, past the top face
hollow = outer - cavity

out = Path(__file__).resolve().parent / "out"
out.mkdir(exist_ok=True)
export_stl(hollow, str(out / "test_cube2.stl"))
m = Mesher(); m.add_shape(hollow, linear_deflection=0.01); m.write(str(out / "test_cube2.3mf"))
bb = hollow.bounding_box()
print("volume mm3:", round(hollow.volume, 3), "size:", round(bb.size.X, 3), round(bb.size.Y, 3), round(bb.size.Z, 3))