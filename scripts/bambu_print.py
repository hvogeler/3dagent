#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.10"
# dependencies = ["paho-mqtt>=2.0"]
# ///
"""Start a print of a .gcode.3mf already uploaded to the printer's SD card root.
Usage: bambu_print.py <file.gcode.3mf> <ams_slot 1-4> [--bed textured_plate|cool_plate] [--watch seconds]
Only run after explicit user approval; the user must be at the printer."""
import argparse, json, ssl, time
from pathlib import Path
import paho.mqtt.client as mqtt

ap = argparse.ArgumentParser()
ap.add_argument("file"); ap.add_argument("slot", type=int)
ap.add_argument("--approved", action="store_true", help="REQUIRED: the user explicitly approved this print and is at the printer with a clear plate")
ap.add_argument("--bed", default="textured_plate"); ap.add_argument("--watch", type=int, default=45)
a = ap.parse_args()
if not a.approved:
    raise SystemExit("refusing to start: pass --approved only after the user explicitly confirmed this print")
env = dict(l.split("=", 1) for l in (Path(__file__).resolve().parent.parent / ".env").read_text().split("\n") if "=" in l)
ip, serial, code = env["BAMBU_IP"], env["BAMBU_SERIAL"], env["BAMBU_ACCESS_CODE"]
name = a.file.removesuffix(".gcode.3mf")
cmd = {"print": {"sequence_id": "100", "command": "project_file", "param": "Metadata/plate_1.gcode",
    "project_id": "0", "profile_id": "0", "task_id": "0", "subtask_id": "0", "subtask_name": name,
    "url": f"ftp:///{a.file}", "md5": "", "timelapse": True, "bed_type": a.bed, "bed_leveling": True,  # one "l", as Bambu Studio sends it
    "flow_cali": False, "vibration_cali": False, "layer_inspect": False, "use_ams": True,
    "ams_mapping": [a.slot - 1], "skip_objects": None}}
state, sent = {}, []
def on_connect(c, u, f, rc, p=None):
    c.subscribe(f"device/{serial}/report")
    if sent:  # once only: never restart a print after a reconnect
        return
    sent.append(True)
    c.publish(f"device/{serial}/request", json.dumps(cmd))
    print("start command sent", flush=True)
def on_message(c, u, m):
    d = json.loads(m.payload)
    if "print" in d:
        p = d["print"]
        if p.get("command") == "project_file":
            print("printer reply:", json.dumps(p))
        state.update(p)
c = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
c.username_pw_set("bblp", code); c.tls_set(cert_reqs=ssl.CERT_NONE); c.tls_insecure_set(True)
c.on_connect = on_connect; c.on_message = on_message
c.connect(ip, 8883, 15); c.loop_start()
end = time.time() + a.watch
while time.time() < end:
    time.sleep(5)
    print({k: state.get(k) for k in ("gcode_state", "mc_percent", "stg_cur", "nozzle_temper", "bed_temper", "print_error", "subtask_name")})
c.disconnect(); c.loop_stop()
