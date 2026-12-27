#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.10"
# dependencies = ["paho-mqtt>=2.0"]
# ///
"""Read-only Bambu Lab printer status over LAN MQTT. Sends only a status request ("pushall")."""
import json, os, ssl, sys, time
from pathlib import Path
import paho.mqtt.client as mqtt

def load_env():
    env = {}
    f = Path(__file__).resolve().parent.parent / ".env"
    for line in f.read_text().splitlines():
        if "=" in line and not line.startswith("#"):
            k, v = line.split("=", 1)
            env[k.strip()] = v.strip()
    return env

env = load_env()
ip, serial, code = env["BAMBU_IP"], env["BAMBU_SERIAL"], env["BAMBU_ACCESS_CODE"]
state = {}
result = {"connected": None, "rc": None}

def on_connect(c, u, flags, rc, props=None):
    result["rc"] = str(rc)
    result["connected"] = (rc == 0)
    if rc == 0:
        c.subscribe(f"device/{serial}/report")
        c.publish(f"device/{serial}/request",
                  json.dumps({"pushing": {"sequence_id": "1", "command": "pushall"}}))

def on_message(c, u, msg):
    try:
        data = json.loads(msg.payload)
    except Exception:
        return
    p = data.get("print")
    if p:
        state.update(p)

c = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
c.username_pw_set("bblp", code)
c.tls_set(cert_reqs=ssl.CERT_NONE)
c.tls_insecure_set(True)  # printer uses a self-signed cert
c.on_connect = on_connect
c.on_message = on_message
try:
    c.connect(ip, 8883, 15)
except Exception as e:
    print("CONNECT FAILED:", e); sys.exit(1)
c.loop_start()
deadline = time.time() + 15
while time.time() < deadline and not ("gcode_state" in state and "ams" in state):
    time.sleep(0.3)
c.loop_stop(); c.disconnect()

if "--json" in sys.argv:
    ams_ = state.get("ams", {})
    slots = [{"slot": int(t["id"]) + 1, "type": t.get("tray_type"), "color": t.get("tray_color"),
              "nozzle_min": t.get("nozzle_temp_min"), "nozzle_max": t.get("nozzle_temp_max")}
             for u in ams_.get("ams", []) for t in u.get("tray", [])]
    print(json.dumps({"gcode_state": state.get("gcode_state"), "percent": state.get("mc_percent"),
                      "remaining_min": state.get("mc_remaining_time"), "nozzle": state.get("nozzle_temper"),
                      "bed": state.get("bed_temper"), "print_error": state.get("print_error"),
                      "hms": state.get("hms"), "slots": slots}))
    sys.exit(0 if state else 2)
print("mqtt connected:", result["connected"], "rc:", result["rc"])
if not state:
    print("No status received."); sys.exit(2)
keys = ["gcode_state", "mc_percent", "mc_remaining_time", "subtask_name", "nozzle_temper",
        "nozzle_target_temper", "bed_temper", "bed_target_temper", "wifi_signal", "sdcard",
        "hw_switch_state", "gcode_file", "print_error", "hms"]
for k in keys:
    if k in state:
        print(f"{k}: {state[k]}")
ams = state.get("ams", {})
print("AMS tray_now:", ams.get("tray_now"))
for unit in ams.get("ams", []):
    for t in unit.get("tray", []):
        print(f"  slot {int(t['id'])+1}: {t.get('tray_type','-'):5} color={t.get('tray_color','-')} "
              f"sub={t.get('tray_sub_brands','-')} nozzle={t.get('nozzle_temp_min','?')}-{t.get('nozzle_temp_max','?')}")
