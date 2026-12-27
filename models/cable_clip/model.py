#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.10"
# dependencies = ["build123d"]
# ///
"""Snap-in cable clip with a flat base for double-sided tape.
Printed on its side: the C profile lies in XY, so the snap arms flex along the layers and need no support."""
from math import asin, cos, sin
from pathlib import Path
from build123d import Align, Circle, Mesher, Polygon, Pos, Rectangle, export_stl, extrude

CABLE_D = 6.0      # cable outer diameter
CLEARANCE = 0.2    # radial clearance around the cable
WALL = 1.4         # snap arm thickness
OPENING = 5.2      # gap between the lips (< CABLE_D, so the cable snaps in)
BASE_W = 24.0      # base length (tape side)
BASE_T = 2.4       # base thickness
WIDTH = 10.0       # clip width along the cable = print height

ri = CABLE_D / 2 + CLEARANCE
ro = ri + WALL
rm = (ri + ro) / 2
cy = BASE_T + ri                    # bore is tangent to the top of the base
a = asin((OPENING / 2 + WALL / 2) / rm)  # lip angle from vertical; round lips give the lead-in
far = 4 * ro

profile = Pos(0, cy) * Circle(ro)
profile += Rectangle(BASE_W, BASE_T, align=(Align.CENTER, Align.MIN))
profile -= Pos(0, cy) * Circle(ri)
profile -= Polygon((0, cy), (far * sin(a), cy + far * cos(a)), (-far * sin(a), cy + far * cos(a)), align=None)
for s in (-1, 1):
    profile += Pos(s * rm * sin(a), cy + rm * cos(a)) * Circle(WALL / 2)
profile -= Pos(0, -far) * Rectangle(4 * BASE_W, far, align=(Align.CENTER, Align.MIN))  # keep tape side flat

clip = extrude(profile, WIDTH)
assert len(clip.solids()) == 1, "clip must be a single solid"

out = Path(__file__).resolve().parent / "out"
out.mkdir(exist_ok=True)
solid = clip.solids()[0]
export_stl(solid, str(out / "cable_clip.stl"), tolerance=0.01, angular_tolerance=0.1)
m = Mesher(); m.add_shape(solid, linear_deflection=0.01); m.write(str(out / "cable_clip.3mf"))
bb = solid.bounding_box()
print("volume mm3:", round(solid.volume, 1), "size:", *(round(v, 2) for v in bb.size), "bore:", 2 * ri, "opening:", OPENING)
