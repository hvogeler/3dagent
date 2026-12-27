#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.10"
# dependencies = ["paho-mqtt>=2.0"]
# ///
"""Stop (cancel) the running print. Only on the user's explicit request. Usage: bambu_stop.py --requested-by-user"""
import json, ssl, sys, time
from pathlib import Path
import paho.mqtt.client as mqtt
if "--requested-by-user" not in sys.argv:
    raise SystemExit("refusing to stop: only on the user's explicit request (--requested-by-user)")
env = dict(l.split("=", 1) for l in (Path(__file__).resolve().parent.parent / ".env").read_text().split("\n") if "=" in l)
serial, st = env["BAMBU_SERIAL"], {"_unsent": True}
def pub(c, d): c.publish(f"device/{serial}/request", json.dumps(d), qos=1)
def on_connect(c, u, f, rc, p=None):
    c.subscribe(f"device/{serial}/report")
    if st.pop("_unsent", None):  # once only: never re-send after a reconnect
        pub(c, {"print": {"sequence_id": "200", "command": "stop", "param": ""}}); print("stop command sent", flush=True)
def on_message(c, u, m):
    p = json.loads(m.payload).get("print", {})
    if p.get("command") == "stop": print("reply:", p.get("result"), p.get("reason"), p.get("err_code", ""), flush=True)
    st.update(p)
c = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
c.username_pw_set("bblp", env["BAMBU_ACCESS_CODE"]); c.tls_set(cert_reqs=ssl.CERT_NONE); c.tls_insecure_set(True)
c.on_connect, c.on_message = on_connect, on_message
c.connect(env["BAMBU_IP"], 8883, 15); c.loop_start()
end = time.time() + 25
while time.time() < end and st.get("gcode_state") not in ("FAILED", "IDLE", "FINISH"):
    time.sleep(0.5)
print("state:", st.get("gcode_state")); c.disconnect(); c.loop_stop()
sys.exit(0 if st.get("gcode_state") in ("FAILED", "IDLE", "FINISH") else 1)
