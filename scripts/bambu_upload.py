#!/usr/bin/env python3
"""Upload a .gcode.3mf to the printer's SD card root over FTPS (port 990). Does not start anything.
Usage: bambu_upload.py <file.gcode.3mf>"""
import subprocess, sys
from pathlib import Path
env = dict(l.split("=", 1) for l in (Path(__file__).resolve().parent.parent / ".env").read_text().split("\n") if "=" in l)
f = Path(sys.argv[1])
if not f.name.endswith(".gcode.3mf"):
    raise SystemExit("file must end in .gcode.3mf")
r = subprocess.run(["curl", "-sk", "--max-time", "120", "-u", f"bblp:{env['BAMBU_ACCESS_CODE']}", "-T", str(f),
                    f"ftps://{env['BAMBU_IP']}:990/{f.name}", "-w", "%{response_code}"], capture_output=True, text=True)
if r.stdout.strip()[-3:] != "226":
    raise SystemExit(f"upload failed: {r.stdout} {r.stderr}")
print(f"uploaded {f.name} ({f.stat().st_size} bytes)")
