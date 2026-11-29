"""Turn pipeline outputs into the small, uniform layers the website reads.

Writes, per state, four layers with one shared property schema:
    current_ac, current_pc   today's constituencies (DataMeet / INDIAN-SHAPEFILES)
    model_ac, model_pc       the illustrative simulated plan from redistrict.py

Properties on every feature:
    no        seat number            name      seat name (simulated names are placeholders)
    reserved  "GEN" | "SC" | "ST"    pop       2011 population (null where not computed)
    dev_pct   deviation from state average, % (model only)
    kind      "current" | "model"    illustrative  true on model layers

Outputs:
    ../public/data/sample/<state>/<layer>.geojson   simplified GeoJSON for local development
    ../public/data/sample/<state>/manifest.json     what exists, with labels and sources
    tiles/<state>.pmtiles (only if tippecanoe is installed) for object storage (see docs/DATA_PLAN.md)

Usage:
    python src/build_web_data.py [DATA_DIR] [OUTPUTS_DIR]
Defaults to pipeline/data and pipeline/outputs.
"""
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

import geopandas as gpd

ROOT = Path(__file__).resolve().parents[1]
DATA = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "data"
OUTS = Path(sys.argv[2]) if len(sys.argv) > 2 else ROOT / "outputs"
STATE = "HR"
WEB = ROOT.parent / "public" / "data" / "sample" / STATE.lower()
TILES = ROOT / "tiles"
TOLERANCE_M = 120  # simplification tolerance in metres; keeps each layer well under 300 KB
CRS_M = 32643


def reserved_from_name(name: str) -> str:
    m = re.search(r"\((SC|ST)\)", name or "")
    return m.group(1) if m else "GEN"


def clean_name(name: str) -> str:
    return re.sub(r"\s*\((SC|ST)\)\s*", "", name or "").strip().title()


def simplify(g: gpd.GeoDataFrame) -> gpd.GeoDataFrame:
    g = g.to_crs(CRS_M)
    g["geometry"] = g.geometry.simplify(TOLERANCE_M, preserve_topology=True)
    return g.to_crs(4326)


def write(g: gpd.GeoDataFrame, layer: str) -> None:
    WEB.mkdir(parents=True, exist_ok=True)
    path = WEB / f"{layer}.geojson"
    path.write_text(g.to_json(drop_id=True, to_wgs84=True))
    # Trim coordinate precision to 5 dp (~1 m) to keep files small.
    data = json.loads(path.read_text())

    def rnd(c):
        return [rnd(x) for x in c] if isinstance(c[0], list) else [round(c[0], 5), round(c[1], 5)]

    for f in data["features"]:
        f["geometry"]["coordinates"] = rnd(f["geometry"]["coordinates"])
    path.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")))
    print(f"{path.relative_to(ROOT.parent)}: {len(g)} features, {path.stat().st_size // 1024} KB")


def main():
    cur_ac = gpd.read_file(DATA / "current_ac.geojson")
    cur_ac = gpd.GeoDataFrame({
        "no": cur_ac.AC_NO.astype(int), "name": cur_ac.AC_NAME.map(clean_name),
        "reserved": cur_ac.AC_NAME.map(reserved_from_name), "pc_no": cur_ac.PC_NO.astype(int),
        "pop": None, "dev_pct": None, "kind": "current", "illustrative": False,
    }, geometry=cur_ac.geometry, crs=cur_ac.crs)
    cur_pc = gpd.read_file(DATA / "current_pc.geojson")
    cur_pc = gpd.GeoDataFrame({
        "no": cur_pc.PC_NO.astype(int), "name": cur_pc.PC_NAME.map(clean_name),
        "reserved": cur_pc.PC_NAME.map(reserved_from_name),
        "pop": None, "dev_pct": None, "kind": "current", "illustrative": False,
    }, geometry=cur_pc.geometry, crs=cur_pc.crs)

    def model(path: Path, has_pc: bool) -> gpd.GeoDataFrame:
        g = gpd.read_file(path)
        cols = {
            "no": g.ac_no if has_pc else g.pc_no, "name": g["name"], "reserved": g.reserved,
            "pop": g["pop"].round(0).astype(int), "dev_pct": g.dev_pct.round(2),
            "kind": "model", "illustrative": True,
        }
        if has_pc:
            cols["pc_no"] = g.pc_no
        return gpd.GeoDataFrame(cols, geometry=g.geometry, crs=g.crs)

    layers = {
        "current_ac": cur_ac, "current_pc": cur_pc,
        "model_ac": model(OUTS / "simulated_ac.geojson", True),
        "model_pc": model(OUTS / "simulated_pc.geojson", False),
    }
    for name, g in layers.items():
        write(simplify(g), name)

    metrics = json.loads((OUTS / "metrics.json").read_text())
    manifest = {
        "state": STATE,
        "label": "ILLUSTRATIVE SIMULATION - not an official or predicted delimitation",
        "seed": metrics.get("seed"),
        "layers": {k: f"{k}.geojson" for k in layers},
        "counts": {k: len(v) for k, v in layers.items()},
        "bounds": [round(x, 4) for x in layers["current_pc"].to_crs(4326).total_bounds.tolist()],
        "sources": {
            "current": "datta07/INDIAN-SHAPEFILES (Census-2011 coded; derived from DataMeet / Survey of India layers)",
            "model": "pipeline/src/redistrict.py, GerryChain ReCom on Census 2011 population; see pipeline/METHOD.md",
        },
        "caveats": [
            "Simulated seat names are placeholders taken from the largest tehsil or district.",
            "Within-tehsil population detail is partly modelled; see METHOD.md 'Limits'.",
            f"Geometry simplified to about {TOLERANCE_M} m for the web.",
        ],
    }
    (WEB / "manifest.json").write_text(json.dumps(manifest, indent=2))

    if shutil.which("tippecanoe"):
        TILES.mkdir(exist_ok=True)
        args = ["tippecanoe", "-o", str(TILES / f"{STATE.lower()}.pmtiles"), "--force", "-zg",
                "--drop-densest-as-needed", "--no-tile-size-limit"]
        for name in layers:
            args += ["-L", f"{name}:{WEB / (name + '.geojson')}"]
        subprocess.run(args, check=True)
    else:
        print("tippecanoe not found: skipped PMTiles (GeoJSON sample is enough for local dev)")


if __name__ == "__main__":
    main()
