#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.10"
# dependencies = ["build123d"]
# ///
"""15 x 15 x 15 mm test cube."""
from pathlib import Path
from build123d import Box, export_stl, Align, Mesher

SIZE = 15.0
cube = Box(SIZE, SIZE, SIZE, align=(Align.CENTER, Align.CENTER, Align.MIN))
out = Path(__file__).resolve().parent / "out"
out.mkdir(exist_ok=True)
export_stl(cube, str(out / "test_cube.stl"))
m = Mesher(); m.add_shape(cube, linear_deflection=0.01); m.write(str(out / "test_cube.3mf"))
bb = cube.bounding_box()
print("volume mm3:", round(cube.volume, 3), "size:", round(bb.size.X, 3), round(bb.size.Y, 3), round(bb.size.Z, 3))
