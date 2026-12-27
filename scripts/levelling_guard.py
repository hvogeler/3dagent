#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.10"
# dependencies = ["paho-mqtt>=2.0"]
# ///
"""Watch a print's start routine and report whether bed levelling (stage 1) runs. Exits as soon as that is known.
With --stop-if-skipped (only if the user authorised it for this print) it stops the print when levelling is skipped.
Start it just before the print. Exit: 0 levelling ran, 3 skipped, 4 print ended early, 5 timeout.
Usage: levelling_guard.py [--stop-if-skipped]"""
import json, ssl, sys, time
from pathlib import Path
import paho.mqtt.client as mqtt

ROOT = Path(__file__).resolve().parent.parent
env = dict(l.split("=", 1) for l in (ROOT / ".env").read_text().split("\n") if "=" in l)
serial = env["BAMBU_SERIAL"]
st = {"stage": None, "wiped": False, "active": False, "verdict": None, "gcode_state": None}

def on_connect(c, u, f, rc, p=None):
    c.subscribe(f"device/{serial}/report")
    print("guard connected", flush=True)

def on_message(c, u, m):
    p = json.loads(m.payload).get("print", {})
    g, s = p.get("gcode_state"), p.get("stg_cur")
    if g:
        st["gcode_state"] = g
    if p.get("hms"):
        print(time.strftime("%H:%M:%S"), "hms", p["hms"], flush=True)
    if g in ("PREPARE", "RUNNING"):
        st["active"] = True
    if st["active"] and g in ("FAILED", "FINISH"):
        st["verdict"] = st["verdict"] or "ended"
    if s is None or s == st["stage"]:
        return
    st["stage"] = s
    print(time.strftime("%H:%M:%S"), "stage", s, flush=True)
    if s == 14:                       # nozzle wipe, the step right before levelling
        st["wiped"] = True
    elif s == 1:
        st["verdict"] = st["verdict"] or "levelled"
    elif s in (13, 0) and st["wiped"]:  # homing or printing without levelling
        st["verdict"] = st["verdict"] or "skipped"

c = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
c.username_pw_set("bblp", env["BAMBU_ACCESS_CODE"]); c.tls_set(cert_reqs=ssl.CERT_NONE); c.tls_insecure_set(True)
c.on_connect, c.on_message = on_connect, on_message
c.connect(env["BAMBU_IP"], 8883, 30); c.loop_start()
end = time.time() + 15 * 60
while time.time() < end and not st["verdict"]:
    time.sleep(0.2)
v = st["verdict"] or "timeout"
print("verdict:", v, flush=True)
if v == "skipped" and "--stop-if-skipped" in sys.argv:
    # use this connection: the printer refuses new ones when several clients are connected
    c.publish(f"device/{serial}/request", json.dumps({"print": {"sequence_id": "200", "command": "stop", "param": ""}}), qos=1).wait_for_publish(10)
    end = time.time() + 20
    while time.time() < end and st["gcode_state"] != "FAILED":
        time.sleep(0.2)
    print("stop sent, state:", st["gcode_state"], flush=True)
sys.exit({"levelled": 0, "skipped": 3, "ended": 4}.get(v, 5))
