#!/usr/bin/env python3
"""Grab one camera frame (JPEG) from a Bambu P1/A1 printer over LAN (TLS port 6000). Read-only.
Usage: bambu_snapshot.py [out.jpg]"""
import socket, ssl, struct, sys
from pathlib import Path

env = dict(l.split("=", 1) for l in (Path(__file__).resolve().parent.parent / ".env").read_text().split("\n") if "=" in l)
out = sys.argv[1] if len(sys.argv) > 1 else "snapshot.jpg"
auth = struct.pack("<IIQ", 0x40, 0x3000, 0) + b"bblp".ljust(32, b"\0") + env["BAMBU_ACCESS_CODE"].encode().ljust(32, b"\0")
ctx = ssl.create_default_context(); ctx.check_hostname = False; ctx.verify_mode = ssl.CERT_NONE

def read_exact(s, n):
    buf = b""
    while len(buf) < n:
        chunk = s.recv(n - len(buf))
        if not chunk:
            raise SystemExit("connection closed")
        buf += chunk
    return buf

with socket.create_connection((env["BAMBU_IP"], 6000), timeout=15) as sock:
    with ctx.wrap_socket(sock) as s:
        s.sendall(auth)
        hdr = read_exact(s, 16)
        size = struct.unpack("<I", hdr[:4])[0]
        if size > 5_000_000:
            raise SystemExit(f"unexpected frame size {size}")
        img = read_exact(s, size)
if img[:2] != b"\xff\xd8":
    raise SystemExit("not a JPEG")
Path(out).write_bytes(img)
print(f"saved {out} ({len(img)} bytes)")
