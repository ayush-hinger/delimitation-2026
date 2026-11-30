# Pipeline

Python pipeline that draws an **illustrative** constituency plan for every Indian state and union
territory under a uniform +50% seat increase, and exports it for the website. Read
[METHOD.md](METHOD.md) for the rules, outputs and limits.

```bash
cd pipeline
python -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt

src/fetch_data.sh /tmp/dl              # state shapefiles (datta07/INDIAN-SHAPEFILES)
python src/fetch_census.py             # Census 2011 PCA workbooks, all 640 districts (~360 MB)
./src/run_all.sh                       # every state, three at a time, biggest first
python src/run_state.py HR             # or just one state
python src/summarise.py                # -> outputs/all_india.json, ../data/model-summary.json
python src/build_web_data.py           # -> ../public/data/sample/<code>/, ../data/map-layers.json
```

| File | What it does |
|---|---|
| `src/states.py` | Per-state config: census state code, shapefile folders, seat counts from `../data/states.json` |
| `src/census.py`, `src/fetch_census.py` | Census 2011 PCA at town/village/ward level |
| `src/build_units.py` | Building blocks and the adjacency graph |
| `src/run_state.py` | Seat apportionment, GerryChain ReCom, reservation, metrics, per-state output |
| `src/run_all.sh` | Runs every state, three at a time; logs in `outputs/logs/<CODE>.log` |
| `src/summarise.py` | National summary across all states |
| `src/build_web_data.py` | Simplified web layers and the index the site reads |
| `src/make_maps.py` | The Haryana comparison PNG |

Notes:

- Large generated files (`outputs/states/`, `data/*.geojson`, `*.pmtiles`, downloaded census
  workbooks beyond Haryana's) are git-ignored. Rebuild them with the commands above. What ships in
  the repo is the simplified web layers under `public/data/sample/` and the summary JSON.
- A run is deterministic (seed 2026). A whole-country run takes a few hours on four cores.
- A state that fails leaves `outputs/states/<CODE>/FAILED.txt` with the traceback; the rest carry on.
