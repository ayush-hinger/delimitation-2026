# Pipeline

Python pipeline that draws an **illustrative** constituency plan for one state (Haryana so far) and
exports it for the website. Read [METHOD.md](METHOD.md) for the rules, results and limits.

```bash
cd pipeline
python -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
src/fetch_data.sh /tmp/dl            # shapefiles from GitHub; Census PCA workbooks are in data/census_pca_tv/
python src/prepare_units.py /tmp/dl  # units + adjacency graph -> data/
python src/redistrict.py             # GerryChain ReCom (~2.5 min) -> outputs/
python src/make_maps.py              # comparison PNG
python src/build_web_data.py         # -> ../public/data/sample/hr/ (+ tiles/hr.pmtiles with tippecanoe)
```

Notes:

- Large generated files (`data/*.geojson`, `data/units_graph.json`, `outputs/*.geojson`, `*.pmtiles`)
  are git-ignored. Rebuild them with the commands above.
- `outputs/*.csv`, `metrics.json` and the PNG are committed from the 2026-11-29 prototype run.
  `prepare_units.py` has since been updated to join village-level PCA; METHOD.md and the committed
  outputs describe the earlier run, so re-run the pipeline and update METHOD.md before publishing
  any Haryana numbers.
- Census PCA town/village workbooks for Haryana's 21 districts are in `data/census_pca_tv/`
  (Census of India 2011).
