#!/usr/bin/env bash
# After a full run: re-run any state that failed, or whose worst seat is more than 10% from average
# (AC) / 10% (PC), using the current code. One pass: runs are deterministic, so repeating a state would not change it.
set -u
cd "$(dirname "$0")/.."
for pass in 1; do
  todo=$(python3 - <<'PY'
import json, pathlib
bad = []
for d in sorted(pathlib.Path("outputs/states").iterdir()):
    if (d / "FAILED.txt").exists() or not (d / "metrics.json").exists():
        bad.append(d.name); continue
    m = json.loads((d / "metrics.json").read_text())
    a = (m.get("assembly") or {}).get("max_dev_pct", 0)
    if a > 10 or m["lok_sabha"]["max_dev_pct"] > 10:
        bad.append(d.name)
print(" ".join(bad))
PY
)
  [ -z "$todo" ] && { echo "no outliers left"; break; }
  echo "pass $pass re-running: $todo"
  for c in $todo; do rm -rf "outputs/states/$c"; done
  ./src/run_all.sh $todo
done
echo "RERUN DONE"
