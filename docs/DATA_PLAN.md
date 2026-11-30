# Data plan

Source research: "Delimitation 2026: data sources and plan" (project doc, 2026-11-29). This file is
the working summary for the codebase. Every figure shown on the site must trace to a source listed
in `data/states.json` or to a pipeline output with its method note.

## 1. Seat counts (done for the foundation, needs official citations)

- `data/states.json`: current Lok Sabha and assembly seats per state/UT, Census 2011 population.
- Rule: new seats = current x 1.5, **rounded half up** (the bill does not state a rounding rule; the
  site says so). Gives 824 Lok Sabha seats, under the 850 cap (815 states + 35 UTs); every assembly
  stays under the new 650 cap.
- Comparison only: the same total split by 2011 population (Sainte-Laguë, minimum one seat). The bill
  freezes inter-state shares until 2051, so this is never presented as the bill's outcome.
- **To do:** replace the secondary seat-count citations with the Delimitation Order 2008, the J&K
  order (2022) and the Assam order (2023); machine-check populations against the PCA state file
  (they already sum to the India total, 1,210,854,977).

## 2. Current boundaries

| Source | Licence | Use |
|---|---|---|
| DataMeet AC and PC layers (github.com/datameet/maps) | CC BY 2.5 India | Base for all states |
| ECI map server exports (Assam 2023, J&K 2022) | Terms unclear | Patch those two states |
| datta07/INDIAN-SHAPEFILES | DataMeet-derived | Used by the Haryana pipeline (Census-2011 codes) |

Known gaps: Arunachal, Manipur, Nagaland and Jharkhand still use 1970s lines; Telangana seats are
tagged as Andhra Pradesh in DataMeet; DataMeet notes a position shift, so spot-check against the 2008
order maps.

## 3. Population for drawing new lines

- Census 2011 village/town/ward PCA (data.gov.in, Census NADA): total, SC and ST population.
- Village polygons + keys: SHRUG (CC BY-NC-SA 4.0, **non-commercial**) or Census-coded village
  shapes (INDIAN-SHAPEFILES, DataMeet villages) for a commercial-safe path.
- Check each join by comparing 2011 totals per current seat with the 2001 totals in the 2008 orders
  (India grew 17.7% in 2001-2011; big outliers mean a bad join).

## 4. Model (pipeline/)

Per state: apportion assembly seats to districts, draw them from village or tehsil blocks with
GerryChain ReCom (balanced, contiguous, compact, tehsils kept whole), group whole assembly seats
into Lok Sabha seats, reserve ST then SC seats by share (Arts. 330, 332; Delimitation Act s.9).
**All 36 states and union territories are modelled.** See `pipeline/METHOD.md` for the rules,
outputs and limits, and `data/model-summary.json` for the per-state results. Show the plan as
*one* example; later, show the range across many plans.

Twelve states and UTs have no open village outlines (Maharashtra, Himachal, J&K, Ladakh, Sikkim,
Arunachal, Nagaland, Manipur, Mizoram, Meghalaya, DNH&DD) and are drawn from tehsil blocks, which
is coarser. Getting village outlines for them, and ward outlines anywhere, are the two biggest
data wins left.

## 5. Web layers and tiles

Every state publishes four layers with one property schema (`no, name, reserved, pop, dev_pct, kind,
illustrative`):

```
current_ac  current_pc  model_ac  model_pc
```

- Today: simplified GeoJSON at `public/data/sample/<state>/<layer>.geojson` + `manifest.json`,
  built by `pipeline/src/build_web_data.py`, which simplifies each layer until it fits 260 KB so
  the whole country can be served as static files.
- Production: one PMTiles archive per state, `<state>.pmtiles`, with those four source-layers,
  built by the same script when `tippecanoe` is installed. Host on object storage (e.g. Cloudflare R2)
  with CORS and HTTP range requests, and set `NEXT_PUBLIC_TILES_BASE` to that folder.
- `pipeline/src/build_web_data.py` records what was built in `data/map-layers.json`, which
  `src/lib/mapData.ts` reads. A state missing from that file shows labelled placeholder shapes.

Layout on storage:

```
<TILES_BASE>/
  hr.pmtiles
  up.pmtiles
  ...
```

## 6. Open questions

- Rounding of odd seat counts (half up assumed).
- Licence path if the site ever carries ads or sponsors (SHRUG is non-commercial).
- Sources for states still on 1970s lines.
- Whether to switch to the 2027 Census if it is published before the Commission finishes.
- The bill may change or fail; seat counts live in one file so the site can update in a day.
