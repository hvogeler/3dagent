#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.10"
# dependencies = ["paho-mqtt>=2.0"]
# ///
"""Read-only: log every change of state, stage, HMS alert and error during a print. Start it just before the print.
Exits when a print that was seen active ends (FINISH/FAILED), or after --max-min minutes.
Usage: log_events.py [--max-min 60]"""
import json, ssl, sys, time
from pathlib import Path
import paho.mqtt.client as mqtt

max_min = float(sys.argv[sys.argv.index("--max-min") + 1]) if "--max-min" in sys.argv else 60
env = dict(l.split("=", 1) for l in (Path(__file__).resolve().parent.parent / ".env").read_text().split("\n") if "=" in l)
serial = env["BAMBU_SERIAL"]
KEYS = ("gcode_state", "stg_cur", "hms", "print_error")
seen, run = {}, {"active": False, "done": False}

def hms_codes(items):
    out = []
    for h in items or []:
        a, c = h.get("attr", 0), h.get("code", 0)
        out.append(f"{a >> 16:04X}-{a & 0xFFFF:04X}-{c >> 16:04X}-{c & 0xFFFF:04X}")
    return out

def on_connect(c, u, f, rc, p=None):
    c.subscribe(f"device/{serial}/report")
    c.publish(f"device/{serial}/request", json.dumps({"pushing": {"sequence_id": "1", "command": "pushall"}}))

def on_message(c, u, m):
    p = json.loads(m.payload).get("print", {})
    for k in KEYS:
        if k in p:
            v = hms_codes(p[k]) if k == "hms" else p[k]
            if seen.get(k, "unset") != v:
                seen[k] = v
                print(time.strftime("%H:%M:%S"), k, v, flush=True)
    s = p.get("gcode_state")
    if s in ("PREPARE", "RUNNING", "PAUSE"):
        run["active"] = True
    elif s in ("FINISH", "FAILED") and run["active"]:
        run["done"] = True

c = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
c.username_pw_set("bblp", env["BAMBU_ACCESS_CODE"]); c.tls_set(cert_reqs=ssl.CERT_NONE); c.tls_insecure_set(True)
c.on_connect, c.on_message = on_connect, on_message
c.connect(env["BAMBU_IP"], 8883, 30); c.loop_start()
end = time.time() + max_min * 60
while time.time() < end and not run["done"]:
    time.sleep(1)
print("ended:", seen.get("gcode_state"), flush=True)
