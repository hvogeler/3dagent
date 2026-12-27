#!/bin/bash
# Read-only: camera frame + status every 45 s until the print ends. Reads from the running dashboard, so it needs
# no extra printer connection (the printer accepts only about four). Usage: watch_print.sh [max_minutes]
cd "$(dirname "$0")/.."
url=http://localhost:8765
end=$(( $(date +%s) + ${1:-30} * 60 ))
while [ "$(date +%s)" -lt "$end" ]; do
  ts=$(date +%H%M%S)
  curl -s -m 15 -o "snapshots/watch_$ts.jpg" "$url/api/snapshot.jpg"
  st=$(curl -s -m 5 "$url/api/status" | python3 -c "import json,sys; d=json.load(sys.stdin); print(d['state'], d['percent'], '%', d['remaining_min'], 'min', 'layer', d['layer'], '/', d['total_layers'], 'hms', d['hms'], 'error', d['error'])" 2>/dev/null || echo "dashboard unreachable")
  echo "$ts $st"
  case "$st" in FINISH*|FAILED*) exit 0;; esac
  sleep 45
done
echo "time limit reached, print may still be running"
