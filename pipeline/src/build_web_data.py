"""Turn the per-state pipeline outputs into the layers the website reads.

    python src/build_web_data.py            # every state under outputs/states/
    python src/build_web_data.py HR UP      # only these

For each state it writes four layers with one shared property schema:
    current_ac, current_pc   today's constituencies (DataMeet-derived outlines)
    model_ac, model_pc       the illustrative simulated plan from run_state.py

Properties on every feature:
    no        seat number            name      seat name (simulated names are placeholders)
    reserved  "GEN" | "SC" | "ST"    pop       2011 population (null on current layers)
    dev_pct   deviation from the state average, % (model only)
    kind      "current" | "model"    illustrative  true on model layers

Outputs:
    ../public/data/sample/<code>/<layer>.geojson   simplified for the web
    ../public/data/sample/<code>/manifest.json     counts, bounds, sources, caveats
    ../data/map-layers.json                        index the site reads to know what exists
    tiles/<code>.pmtiles                           only if tippecanoe is installed

Geometry is simplified until each layer fits BUDGET_KB, so the whole country can be served as
static files. Replace this with PMTiles on object storage before launch (docs/DATA_PLAN.md).
"""
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

import geopandas as gpd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import CRS
from states import config

ROOT = Path(__file__).resolve().parents[1]
STATES_DIR = ROOT / "outputs" / "states"
WEB_ROOT = ROOT.parent / "public" / "data" / "sample"
INDEX = ROOT.parent / "data" / "map-layers.json"
TILES = ROOT / "tiles"
BUDGET_KB = 260
TOLERANCES = [60, 120, 200, 320, 500, 800, 1200, 2000]
LABEL = "ILLUSTRATIVE SIMULATION - not an official or predicted delimitation"


def reserved_from_name(name: str) -> str:
    m = re.search(r"\((SC|ST)\)", str(name or ""), re.I)
    return m.group(1).upper() if m else "GEN"


def clean_name(name: str) -> str:
    return re.sub(r"\s*\((SC|ST)\)\s*", "", str(name or ""), flags=re.I).strip().title()


def col(g, *names):
    low = {c.lower(): c for c in g.columns}
    for n in names:
        if n in low:
            return g[low[n]]
    return None


def write(g: gpd.GeoDataFrame, path: Path) -> int:
    """Simplify until the file fits the budget, then write it with 5 dp coordinates."""
    gm = g.to_crs(CRS)
    path.parent.mkdir(parents=True, exist_ok=True)
    for tol in TOLERANCES:
        s = gm.copy()
        s["geometry"] = gm.geometry.simplify(tol, preserve_topology=True).buffer(0)
        data = json.loads(s.to_crs(4326).to_json(drop_id=True))

        def rnd(c):
            return [rnd(x) for x in c] if isinstance(c[0], list) else [round(c[0], 5), round(c[1], 5)]

        for f in data["features"]:
            f["geometry"]["coordinates"] = rnd(f["geometry"]["coordinates"])
        text = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
        if len(text.encode()) <= BUDGET_KB * 1024 or tol == TOLERANCES[-1]:
            path.write_text(text)
            return tol
    raise AssertionError


def layers_for(code: str) -> dict:
    d = STATES_DIR / code
    out = {}
    for name, f, kind in [("current_ac", "current_ac.geojson", "current"),
                          ("current_pc", "current_pc.geojson", "current"),
                          ("model_ac", "simulated_ac.geojson", "model"),
                          ("model_pc", "simulated_pc.geojson", "model")]:
        p = d / f
        if not p.exists():
            continue
        g = gpd.read_file(p)
        if g.empty:
            continue
        is_ac = name.endswith("_ac")
        no = col(g, "ac_no", "pc_no", "no")
        nm = col(g, "name", "ac_name", "pc_name")
        res = col(g, "reserved")
        frame = {
            "no": no.astype(int) if no is not None else range(1, len(g) + 1),
            "name": nm.map(clean_name) if nm is not None else [f"Seat {i}" for i in range(1, len(g) + 1)],
            "reserved": res.astype(str) if res is not None else (nm.map(reserved_from_name) if nm is not None else "GEN"),
            "pop": col(g, "pop").round(0).astype("Int64") if col(g, "pop") is not None else None,
            "dev_pct": col(g, "dev_pct").round(2) if col(g, "dev_pct") is not None else None,
            "kind": kind,
            "illustrative": kind == "model",
        }
        if is_ac and col(g, "pc_no") is not None and name == "model_ac":
            frame["pc_no"] = col(g, "pc_no").astype(int)
        out[name] = gpd.GeoDataFrame({k: v for k, v in frame.items() if v is not None},
                                     geometry=g.geometry, crs=g.crs)
    return out


def build(code: str) -> dict | None:
    layers = layers_for(code)
    if not layers:
        print(f"{code}: no outputs, skipped")
        return None
    cfg = config(code)
    web = WEB_ROOT / code.lower()
    web.mkdir(parents=True, exist_ok=True)
    tol_used, sizes = {}, {}
    for name, g in layers.items():
        p = web / f"{name}.geojson"
        tol_used[name] = write(g, p)
        sizes[name] = p.stat().st_size // 1024
    metrics_path = STATES_DIR / code / "metrics.json"
    metrics = json.loads(metrics_path.read_text()) if metrics_path.exists() else {}
    base = layers["current_pc"] if "current_pc" in layers else next(iter(layers.values()))
    manifest = {
        "state": code, "name": cfg["name"], "label": LABEL, "seed": metrics.get("seed"),
        "layers": {k: f"{k}.geojson" for k in layers},
        "counts": {k: len(v) for k, v in layers.items()},
        "size_kb": sizes, "simplify_m": tol_used,
        "bounds": [round(x, 4) for x in base.to_crs(4326).total_bounds.tolist()],
        "units_from": metrics.get("data", {}).get("units_from"),
        "sources": {
            "current": "datta07/INDIAN-SHAPEFILES (Census-2011 coded; derived from DataMeet / Survey of India layers)",
            "model": "pipeline/src/run_state.py, GerryChain ReCom on Census 2011 population; see pipeline/METHOD.md",
        },
        "caveats": [
            "Simulated seat names are placeholders taken from the largest tehsil or district.",
            "Population inside a tehsil is partly modelled; see METHOD.md 'Limits'.",
            "Geometry simplified for the web; see simplify_m (metres).",
        ],
    }
    (web / "manifest.json").write_text(json.dumps(manifest, indent=2))
    print(f"{code}: " + ", ".join(f"{k} {len(v)}f/{sizes[k]}KB@{tol_used[k]}m" for k, v in layers.items()))

    if shutil.which("tippecanoe"):
        TILES.mkdir(exist_ok=True)
        args = ["tippecanoe", "-o", str(TILES / f"{code.lower()}.pmtiles"), "--force", "-zg",
                "--drop-densest-as-needed", "--no-tile-size-limit"]
        for name in layers:
            args += ["-L", f"{name}:{web / (name + '.geojson')}"]
        subprocess.run(args, check=True)
    return manifest


def main(codes: list[str]) -> None:
    all_codes = sorted(p.name for p in STATES_DIR.iterdir() if p.is_dir())
    codes = codes or all_codes
    prev = json.loads(INDEX.read_text()).get("states", {}) if INDEX.exists() else {}
    if not sys.argv[1:]:  # a full rebuild also drops states that are no longer built
        for stale in set(prev) - set(all_codes):
            del prev[stale]
            shutil.rmtree(WEB_ROOT / stale.lower(), ignore_errors=True)
            print(f"{stale}: removed, no outputs")
    for code in codes:
        m = build(code)
        if m:
            prev[code] = {k: m[k] for k in ["name", "bounds", "counts", "units_from"]}
    INDEX.write_text(json.dumps({
        "$comment": "States whose map layers are built, written by pipeline/src/build_web_data.py. "
                    "src/lib/mapData.ts reads this to decide which states show real outlines.",
        "label": LABEL,
        "states": dict(sorted(prev.items())),
    }, indent=2) + "\n")
    print(f"{len(prev)} states in {INDEX.relative_to(ROOT.parent)}")


if __name__ == "__main__":
    main(sys.argv[1:])
