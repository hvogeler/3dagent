#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.10"
# dependencies = ["paho-mqtt>=2.0"]
# ///
"""Read-only print progress dashboard for the Bambu P1S. Open http://<this-mac>:8765 on any device in the LAN (iPad, phone).
Holds one MQTT connection (status only, never sends commands except the periodic status request) and serves the camera frame on demand.
Usage: dashboard.py [--port 8765] [--host 0.0.0.0]"""
import argparse, json, socket, ssl, struct, threading, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import paho.mqtt.client as mqtt

ap = argparse.ArgumentParser()
ap.add_argument("--port", type=int, default=8765); ap.add_argument("--host", default="0.0.0.0")
args = ap.parse_args()
env = dict(l.split("=", 1) for l in (Path(__file__).resolve().parent.parent / ".env").read_text().split("\n") if "=" in l)
IP, SERIAL, CODE = env["BAMBU_IP"], env["BAMBU_SERIAL"], env["BAMBU_ACCESS_CODE"]

state, last_msg = {}, [0.0]
def on_connect(c, u, f, rc, p=None):
    c.subscribe(f"device/{SERIAL}/report"); request_all(c)
def request_all(c):
    c.publish(f"device/{SERIAL}/request", json.dumps({"pushing": {"sequence_id": "1", "command": "pushall"}}))
def on_message(c, u, m):
    try: d = json.loads(m.payload)
    except Exception: return
    if "print" in d:
        state.update(d["print"]); last_msg[0] = time.time()
cli = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
cli.username_pw_set("bblp", CODE); cli.tls_set(cert_reqs=ssl.CERT_NONE); cli.tls_insecure_set(True)
cli.on_connect, cli.on_message = on_connect, on_message
cli.reconnect_delay_set(2, 30)
cli.connect_async(IP, 8883, 30); cli.loop_start()
def refresher():
    while True:
        time.sleep(30); request_all(cli)
threading.Thread(target=refresher, daemon=True).start()

frame = {"t": 0.0, "jpg": b""}; frame_lock = threading.Lock()
def get_frame():
    with frame_lock:
        if time.time() - frame["t"] < 2.5 and frame["jpg"]:
            return frame["jpg"]
        ctx = ssl.create_default_context(); ctx.check_hostname = False; ctx.verify_mode = ssl.CERT_NONE
        auth = struct.pack("<IIQ", 0x40, 0x3000, 0) + b"bblp".ljust(32, b"\0") + CODE.encode().ljust(32, b"\0")
        def rd(s, n):
            b = b""
            while len(b) < n:
                ch = s.recv(n - len(b))
                if not ch: raise IOError("closed")
                b += ch
            return b
        try:
            with socket.create_connection((IP, 6000), timeout=8) as sk, ctx.wrap_socket(sk) as s:
                s.sendall(auth); size = struct.unpack("<I", rd(s, 16)[:4])[0]
                if size < 5_000_000: frame.update(t=time.time(), jpg=rd(s, size))
        except Exception:
            pass
        return frame["jpg"]

def summary():
    s = state
    ams = s.get("ams", {})
    slots = [{"slot": int(t["id"]) + 1, "type": t.get("tray_type"), "color": (t.get("tray_color") or "")[:6]}
             for u in ams.get("ams", []) for t in u.get("tray", [])]
    return {"state": s.get("gcode_state"), "percent": s.get("mc_percent"), "remaining_min": s.get("mc_remaining_time"),
            "layer": s.get("layer_num"), "total_layers": s.get("total_layer_num"), "job": s.get("subtask_name") or s.get("gcode_file"),
            "nozzle": s.get("nozzle_temper"), "nozzle_target": s.get("nozzle_target_temper"),
            "bed": s.get("bed_temper"), "bed_target": s.get("bed_target_temper"), "speed": s.get("spd_lvl"),
            "wifi": s.get("wifi_signal"), "error": s.get("print_error"), "hms": s.get("hms") or [],
            "active_slot": (int(ams["tray_now"]) + 1) if str(ams.get("tray_now", "255")) not in ("255", "254") and ams.get("tray_now") is not None else None,
            "slots": slots, "age_s": round(time.time() - last_msg[0], 1) if last_msg[0] else None}

PAGE = """<!doctype html><html><head><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1">
<title>P1S progress</title><style>
:root{color-scheme:dark}body{margin:0;font:16px -apple-system,system-ui,sans-serif;background:#111418;color:#e8ecf1}
main{max-width:900px;margin:0 auto;padding:16px}h1{font-size:15px;font-weight:600;color:#9aa6b2;margin:0 0 12px;letter-spacing:.04em;text-transform:uppercase}
.card{background:#1a1f26;border-radius:14px;padding:16px;margin-bottom:12px}.row{display:flex;gap:12px;flex-wrap:wrap}.row>div{flex:1;min-width:120px}
.big{font-size:44px;font-weight:700;line-height:1}.lbl{color:#8b97a4;font-size:12px;text-transform:uppercase;letter-spacing:.05em;margin-bottom:4px}
.bar{height:16px;background:#2a323c;border-radius:8px;overflow:hidden;margin:12px 0 6px}.bar>i{display:block;height:100%;background:#3ddc97;width:0;transition:width .6s}
.pill{display:inline-block;padding:3px 12px;border-radius:99px;font-weight:600;font-size:14px;background:#2a323c}
.RUNNING{background:#1f6f4a}.FINISH{background:#2563eb}.FAILED{background:#b42318}.PAUSE{background:#b7791f}.IDLE{background:#3a4350}
.slot{display:inline-flex;align-items:center;gap:8px;margin:4px 14px 4px 0}.sw{width:22px;height:22px;border-radius:50%;border:2px solid #3a4350}.act .sw{border-color:#fff;box-shadow:0 0 0 2px #3ddc97}
img{width:100%;border-radius:10px;display:block;background:#000;min-height:120px}.warn{color:#ffb4a8}.small{color:#8b97a4;font-size:13px}
</style></head><body><main><h1>Bambu P1S &middot; print progress</h1>
<div class=card><div class=row><div><div class=lbl>State</div><span id=state class=pill>&hellip;</span><div id=job class=small style="margin-top:8px"></div></div>
<div><div class=lbl>Progress</div><div class=big id=pct>-</div></div><div><div class=lbl>Time left</div><div class=big id=eta>-</div></div></div>
<div class=bar><i id=fill></i></div><div class=small id=layers></div></div>
<div class=card><div class=row><div><div class=lbl>Nozzle</div><div style="font-size:26px" id=noz>-</div></div><div><div class=lbl>Bed</div><div style="font-size:26px" id=bed>-</div></div>
<div><div class=lbl>Filament (AMS)</div><div id=ams></div></div></div><div id=hms class=warn style="margin-top:8px"></div></div>
<div class=card><div class=lbl>Camera</div><img id=cam alt="camera"><div class=small id=age style="margin-top:6px"></div></div></main>
<script>
const $=id=>document.getElementById(id), t=x=>x==null?'-':Math.round(x);
async function tick(){try{const s=await (await fetch('/api/status',{cache:'no-store'})).json();
$('state').textContent=s.state||'no data';$('state').className='pill '+(s.state||'');$('job').textContent=s.job||'';
$('pct').textContent=s.percent==null?'-':s.percent+'%';$('fill').style.width=(s.percent||0)+'%';
$('eta').textContent=s.remaining_min==null?'-':(s.remaining_min>=60?Math.floor(s.remaining_min/60)+'h ':'')+(s.remaining_min%60)+'m';
$('layers').textContent=s.total_layers?'Layer '+s.layer+' / '+s.total_layers:'';
$('noz').textContent=t(s.nozzle)+' / '+t(s.nozzle_target)+' \\u00b0C';$('bed').textContent=t(s.bed)+' / '+t(s.bed_target)+' \\u00b0C';
$('ams').innerHTML=s.slots.map(x=>'<span class="slot '+(x.slot===s.active_slot?'act':'')+'"><span class=sw style="background:#'+(x.color||'444')+'"></span>'+x.slot+' '+(x.type||'-')+'</span>').join('');
$('hms').textContent=(s.hms.length||s.error)?'Printer alert: '+JSON.stringify(s.hms)+(s.error?' error '+s.error:''):'';
$('age').textContent=s.age_s==null?'waiting for printer...':'updated '+Math.round(s.age_s)+' s ago';}catch(e){$('age').textContent='dashboard unreachable'}}
function cam(){$('cam').src='/api/snapshot.jpg?'+Date.now()}
tick();cam();setInterval(tick,3000);setInterval(cam,4000);
</script></body></html>"""

class H(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def send(self, code, ctype, body):
        self.send_response(code); self.send_header("Content-Type", ctype); self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store"); self.end_headers(); self.wfile.write(body)
    def do_GET(self):
        path = self.path.split("?")[0]
        if path == "/": self.send(200, "text/html; charset=utf-8", PAGE.encode())
        elif path == "/api/status": self.send(200, "application/json", json.dumps(summary()).encode())
        elif path == "/api/snapshot.jpg":
            j = get_frame()
            self.send(200, "image/jpeg", j) if j else self.send(503, "text/plain", b"no frame")
        else: self.send(404, "text/plain", b"not found")

srv = ThreadingHTTPServer((args.host, args.port), H)
try:  # address of the interface that routes to the printer (the Mac may be on several networks)
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as u:
        u.connect((IP, 9)); lan = u.getsockname()[0]
except OSError: lan = "<mac-ip>"
print(f"dashboard on http://{lan}:{args.port}  (read-only)", flush=True)
srv.serve_forever()
