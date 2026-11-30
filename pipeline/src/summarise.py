"""Collect the per-state metrics into one national summary.

    python src/summarise.py   ->  outputs/all_india.json and ../data/model-summary.json

The site reads data/model-summary.json to report how the modelled map was built and how well it
balances population, with every figure traceable to a state's metrics.json.
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from states import CONFIG, config

ROOT = Path(__file__).resolve().parents[1]
STATES_DIR = ROOT / "outputs" / "states"
OUT = ROOT / "outputs" / "all_india.json"
SITE = ROOT.parent / "data" / "model-summary.json"


def outside(code, kind, limit=10.0):
    """How many simulated seats are more than `limit`% from the state average, and how many seats there are."""
    import csv
    f = STATES_DIR / code / f"simulated_{kind}.csv"
    if not f.exists():
        return None
    devs = [abs(float(r["dev_pct"])) for r in csv.DictReader(open(f))]
    return sum(d > limit for d in devs)


def main():
    rows, missing = {}, []
    for code in CONFIG:
        p = STATES_DIR / code / "metrics.json"
        if not p.exists():
            missing.append(code)
            continue
        m = json.loads(p.read_text())
        a, l = m.get("assembly"), m["lok_sabha"]
        rows[code] = {
            "name": m["state"],
            "population_2011": m["population_2011"],
            "units_from": m["data"]["units_from"],
            "units": m["data"]["units"],
            "real_village_share_pct": m["data"]["real_village_share_pct"],
            "assembly": None if not a else {
                "current": a["current"], "simulated": a["simulated"],
                "max_dev_pct": a["max_dev_pct"], "mean_abs_dev_pct": a["mean_abs_dev_pct"],
                "mean_polsby_popper": a["mean_polsby_popper"],
                "sc_reserved": a["sc_reserved"], "st_reserved": a["st_reserved"],
                "districts_paired": a.get("districts_crossed", 0),
                "seats_over_10pct": outside(code, "ac"),
            },
            "lok_sabha": {
                "current": l["current"], "simulated": l["simulated"],
                "max_dev_pct": l["max_dev_pct"], "mean_polsby_popper": l["mean_polsby_popper"],
                "seats_over_10pct": outside(code, "pc"),
                "sc_reserved": l["sc_reserved"], "st_reserved": l["st_reserved"],
            },
            "runtime_s": m.get("runtime_s"),
        }

    def total(path, key):
        return sum(r[path][key] for r in rows.values() if r[path])

    summary = {
        "label": "ILLUSTRATIVE SIMULATION - not an official or predicted delimitation",
        "rule": "Each state's seats x 1.5, rounded half up, on Census 2011 population",
        "states_modelled": len(rows),
        "states_missing": missing,
        "population_2011": sum(r["population_2011"] for r in rows.values()),
        "lok_sabha": {
            "current": total("lok_sabha", "current"), "simulated": total("lok_sabha", "simulated"),
            "sc_reserved": total("lok_sabha", "sc_reserved"), "st_reserved": total("lok_sabha", "st_reserved"),
            "worst_state_max_dev_pct": max((r["lok_sabha"]["max_dev_pct"] for r in rows.values()), default=0),
        },
        "assembly": {
            "current": total("assembly", "current"), "simulated": total("assembly", "simulated"),
            "sc_reserved": total("assembly", "sc_reserved"), "st_reserved": total("assembly", "st_reserved"),
            "worst_state_max_dev_pct": max((r["assembly"]["max_dev_pct"] for r in rows.values() if r["assembly"]),
                                           default=0),
        },
        "seats_over_10pct": {"assembly": total("assembly", "seats_over_10pct"),
                             "lok_sabha": total("lok_sabha", "seats_over_10pct")},
        "states_from_village_polygons": sum(1 for r in rows.values() if r["units_from"].startswith("village")),
        "states_from_tehsil_polygons": sum(1 for r in rows.values() if r["units_from"].startswith("sub-district")),
        "states": rows,
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(summary, indent=2) + "\n")
    SITE.write_text(json.dumps(summary, indent=2) + "\n")
    print(json.dumps({k: v for k, v in summary.items() if k != "states"}, indent=2))
    if missing:
        print("MISSING:", " ".join(missing))


if __name__ == "__main__":
    main()
