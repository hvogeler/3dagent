#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.10"
# dependencies = ["trimesh", "numpy", "matplotlib", "networkx", "lxml"]
# ///
"""Validate a mesh (STL/3MF) for printing and render a 4-view preview PNG.
Usage: preview.py <model.stl|3mf> <out.png> [--max 256 256 250]
Prints a JSON report; exit code 1 if the mesh is not watertight or does not fit the build volume."""
import json, sys
import numpy as np, trimesh
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from mpl_toolkits.mplot3d.art3d import Poly3DCollection

src, out = sys.argv[1], sys.argv[2]
vol = [256, 256, 250]
if "--max" in sys.argv:
    i = sys.argv.index("--max"); vol = [float(x) for x in sys.argv[i + 1:i + 4]]
mesh = trimesh.load(src, force="mesh")
ext = mesh.bounds[1] - mesh.bounds[0]
report = {"file": src, "watertight": bool(mesh.is_watertight), "winding_consistent": bool(mesh.is_winding_consistent),
          "triangles": int(len(mesh.faces)), "size_mm": [round(float(x), 3) for x in ext],
          "volume_mm3": round(float(mesh.volume), 2) if mesh.is_watertight else None,
          "fits_build_volume": bool(all(e <= v for e, v in zip(ext, vol))), "build_volume_mm": vol,
          "bottom_flat_area_mm2": None}
# area of faces lying on the lowest plane (first-layer contact)
low = mesh.bounds[0][2]
flat = [i for i, f in enumerate(mesh.faces) if np.allclose(mesh.vertices[f][:, 2], low, atol=1e-3)]
report["bottom_flat_area_mm2"] = round(float(mesh.area_faces[flat].sum()), 2) if flat else 0.0
fig = plt.figure(figsize=(10, 8))
for n, (el, az, title) in enumerate([(25, -60, "iso"), (90, -90, "top"), (0, -90, "front"), (0, 0, "side")], 1):
    ax = fig.add_subplot(2, 2, n, projection="3d")
    ax.add_collection3d(Poly3DCollection(mesh.vertices[mesh.faces], facecolor="#8aa4c8", edgecolor="#33445a", linewidth=0.15, alpha=0.95))
    c = mesh.bounds.mean(axis=0); r = float(ext.max()) / 2 * 1.05
    ax.set_xlim(c[0] - r, c[0] + r); ax.set_ylim(c[1] - r, c[1] + r); ax.set_zlim(c[2] - r, c[2] + r)
    ax.set_box_aspect((1, 1, 1)); ax.view_init(el, az); ax.set_title(title); ax.set_xlabel("X"); ax.set_ylabel("Y"); ax.set_zlabel("Z")
fig.suptitle(f"{src}  size {report['size_mm']} mm")
fig.savefig(out, dpi=90, bbox_inches="tight")
print(json.dumps(report))
sys.exit(0 if report["watertight"] and report["fits_build_volume"] else 1)
