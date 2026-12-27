#!/usr/bin/env python3
"""Fully flatten a Bambu Studio preset: resolve the 'inherits' chain and 'include' templates into one standalone JSON.
The slicer CLI follows neither reliably (missing start gcode, 200x200 bed, ...).
Usage: flatten_profile.py <filament|machine|process> <preset name> <out.json> [key=value ...]"""
import json, sys
from pathlib import Path

BASE = Path.home() / "Library/Application Support/BambuStudio"
def user_dirs():
    """All Bambu Studio user preset dirs (one per account, plus 'default')."""
    return [d for d in sorted((BASE / "user").glob("*")) if d.is_dir()]

def find(kind, name):
    for d in [u / kind for u in user_dirs()] + [BASE / "system/BBL" / kind]:
        p = d / f"{name}.json"
        if p.exists():
            return p
    raise SystemExit(f"preset not found: {kind}/{name}")

def resolve(kind, name):
    d = json.loads(find(kind, name).read_text())
    merged = resolve(kind, d["inherits"]) if d.get("inherits") else {}
    for inc in d.get("include", []):
        for k, v in resolve(kind, inc).items():
            if k not in ("name", "instantiation", "type", "from", "inherits", "include", "setting_id"):
                merged[k] = v
    merged.update({k: v for k, v in d.items() if k != "include"})
    return merged

if __name__ == "__main__":
    kind, name, out = sys.argv[1:4]
    d = resolve(kind, name)
    d["type"] = kind
    d["name"] = name
    d["from"] = "system"
    d["instantiation"] = "true"
    d["inherits"] = ""
    idkey = {"machine": "printer_settings_id", "process": "print_settings_id", "filament": "filament_settings_id"}[kind]
    d[idkey] = [name] if kind == "filament" else name
    for kv in sys.argv[4:]:
        k, v = kv.split("=", 1)
        d[k] = [v] if isinstance(d.get(k), list) else v
    Path(out).write_text(json.dumps(d, indent=2))
    print("wrote", out, len(d), "keys")
