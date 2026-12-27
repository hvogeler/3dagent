#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.10"
# dependencies = ["paho-mqtt>=2.0"]
# ///
"""Slice a model for the P1S + AMS with Bambu Studio's CLI, verify the G-code, and package a .gcode.3mf.

Usage: slice.py <model.stl|3mf> --name NAME --slot N [--infill 15] [--process "0.20mm Standard @BBL X1C"]
                [--bed "Textured PEI Plate"] [--filament-preset NAME] [--set key=value ...]
Output: jobs/NAME/{plate_1.gcode, NAME.gcode.3mf, report.json, profiles/}. Exit 1 if any G-code check fails."""
import argparse, json, re, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BS = "/Applications/BambuStudio.app/Contents/MacOS/BambuStudio"
ap = argparse.ArgumentParser()
ap.add_argument("model"); ap.add_argument("--name", required=True); ap.add_argument("--slot", type=int, required=True)
ap.add_argument("--infill", default="15"); ap.add_argument("--process", default="0.20mm Standard @BBL X1C")
ap.add_argument("--machine", default="Bambu Lab P1S 0.4 nozzle")
ap.add_argument("--bed", default="Textured PEI Plate"); ap.add_argument("--filament-preset")
ap.add_argument("--set", action="append", default=[], help="extra process override key=value")
a = ap.parse_args()

job = ROOT / "jobs" / a.name; prof = job / "profiles"; prof.mkdir(parents=True, exist_ok=True)

# 1. what is really loaded in the AMS slot?
st = json.loads(subprocess.run(["uv", "run", "--script", str(ROOT / "scripts/bambu_status.py"), "--json"],
                               capture_output=True, text=True, check=True).stdout)
slot = next((s for s in st["slots"] if s["slot"] == a.slot), None)
if not slot or not slot["type"]:
    sys.exit(f"AMS slot {a.slot} is empty or unknown: {st['slots']}")
ftype, colour = slot["type"], "#" + slot["color"][:6]
preset = a.filament_preset or json.loads((ROOT / "config/filaments.json").read_text()).get(ftype)
if not preset:
    sys.exit(f"No filament preset configured for type {ftype} (slot {a.slot}). Ask the user which Bambu Studio preset to use, "
             f"then add it to config/filaments.json or pass --filament-preset.")

# 2. fully merged presets (the CLI does not follow inherits/include on its own)
def flat(kind, name, out, *kv):
    subprocess.run([sys.executable, str(ROOT / "scripts/flatten_profile.py"), kind, name, str(prof / out), *kv],
                   check=True, capture_output=True)
flat("machine", a.machine, "machine.json")
flat("process", a.process, "process.json", f"sparse_infill_density={a.infill}%", f"curr_bed_type={a.bed}", *a.set)
flat("filament", preset, "filament.json", f"filament_colour={colour}")

# 3. slice
out = job / "slice"; out.mkdir(exist_ok=True)
for f in out.glob("*"): f.unlink()
r = subprocess.run([BS, "--slice", "0", "--arrange", "1", "--load-settings", f"{prof/'machine.json'};{prof/'process.json'}",
                    "--load-filaments", str(prof / "filament.json"), "--outputdir", str(out), str(Path(a.model).resolve())],
                   capture_output=True, text=True, timeout=600)
res = json.loads((out / "result.json").read_text()) if (out / "result.json").exists() else {}
gcode = out / "plate_1.gcode"
if res.get("return_code") != 0 or not gcode.exists():
    sys.exit(f"slicing failed: {res.get('error_string')} {r.stderr[-500:]}")

# 4. verify the G-code before anything touches the printer
text = gcode.read_text()
head = text[: text.index("; EXECUTABLE_BLOCK_START")]
def hv(key):
    m = re.search(rf"^; {key} = (.*)$", head, re.M); return m.group(1).strip() if m else None
checks = {}
checks["real_start_routine (AMS load, levelling, load line)"] = all(k in text for k in ("M620 S", "G29 A", "nozzle load line"))
checks["bed_is_256x256"] = hv("printable_area") == "0x0,256x0,256x256,0x256"
checks["infill_matches"] = hv("sparse_infill_density") == f"{a.infill}%"
checks["bed_type_matches"] = hv("curr_bed_type") == a.bed
checks["filament_type_matches_ams"] = hv("filament_type") == ftype
checks["pressure_advance_or_fast_profile"] = float(hv("outer_wall_speed") or 0) > 60  # generic fallback profile uses 60
body = text[text.index("; MACHINE_START_GCODE_END"):]
body = body[: body.index("; MACHINE_END_GCODE_START")] if "; MACHINE_END_GCODE_START" in body else body
xs, ys, zs, hot = [], [], [], 0.0
for l in body.splitlines():
    l = l.split(";")[0]
    if re.match(r"G[01] ", l):
        for ax, v in re.findall(r"([XYZ])(-?[\d.]+)", l):
            if ax == "Z":
                zs.append(float(v))
            elif " E" in l:
                {"X": xs, "Y": ys}[ax].append(float(v))
checks["print_moves_inside_256x256x250"] = (not xs) or (min(xs) >= 0 and max(xs) <= 256 and min(ys) >= 0 and max(ys) <= 256 and max(zs, default=0) <= 250)
tmax = max([float(m) for m in re.findall(r"^M10[49] .*?S([\d.]+)", text, re.M)] or [0])
limit = {"PLA": 250, "PETG": 270}.get(ftype, 260)
checks[f"max_nozzle_temp<= {limit}"] = tmax <= limit
checks["max_bed_temp<=100"] = max([float(m) for m in re.findall(r"^M1[49]0 S([\d.]+)", text, re.M)] or [0]) <= 100
t = re.search(r"total estimated time: (?:(\d+)h )?(?:(\d+)m )?(\d+)s", text)
secs = (int(t.group(1) or 0) * 3600 + int(t.group(2) or 0) * 60 + int(t.group(3))) if t else 0
report = {"name": a.name, "slot": a.slot, "ams_type": ftype, "colour": colour, "filament_preset": preset, "process": a.process,
          "infill": f"{a.infill}%", "bed": a.bed, "est_time_min": round(secs / 60, 1), "weight_g": hv("total filament weight \\[g\\] :") or
          (re.search(r"total filament weight \[g\] : ([\d.]+)", text) or [None, None])[1], "max_nozzle_c": tmax,
          "print_bbox_mm": {"x": [min(xs, default=0), max(xs, default=0)], "y": [min(ys, default=0), max(ys, default=0)], "z_max": max(zs, default=0)},
          "checks": checks, "all_checks_pass": all(checks.values())}
# 5. package
if report["all_checks_pass"]:
    p = subprocess.run([sys.executable, str(ROOT / "scripts/package_gcode_3mf.py"), str(gcode), str(job / f"{a.name}.gcode.3mf"), a.name, ftype, colour],
                       capture_output=True, text=True, check=True)
    report["package"] = str(job / f"{a.name}.gcode.3mf")
(job / "report.json").write_text(json.dumps(report, indent=2))
print(json.dumps(report, indent=2))
sys.exit(0 if report["all_checks_pass"] else 1)
