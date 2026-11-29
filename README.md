# Delimitation 2026

An independent, bilingual (English / हिन्दी) explainer of India's proposed delimitation: how many
seats each state would get under the bill's uniform +50% rule, today's constituency boundaries, and
one **illustrative** way new boundaries could be drawn on Census 2011 population.

> **Illustrative simulation, not official.** Only the Delimitation Commission can draw real
> boundaries. Nothing here predicts its decisions.

## What is here

| Path | What |
|---|---|
| `src/app/[locale]/` | Overview page and one static page per state, in `en` and `hi` |
| `src/components/` | Header and controls, persistent notice, hemicycle, state tiles, explorer (MapLibre or placeholder maps), per-seat plot, method, sources |
| `src/lib/` | Seat model, number formatting (lakh/crore), map data config |
| `data/states.json` | Seat counts and Census 2011 population per state/UT, each with a cited source |
| `messages/` | English and Hindi copy |
| `public/data/sample/hr/` | **Sample** Haryana layers: real current outlines + one simulated plan |
| `pipeline/` | Python redistricting pipeline (Haryana prototype) and method note |
| `docs/DATA_PLAN.md` | Data sources, licences, tile layout and the plan to cover all states |

## Run it

```bash
nvm use            # Node 22
npm install
npm run dev        # open http://localhost:3000/en
```

Set `NEXT_PUBLIC_TILES_BASE` (see `.env.example`) to read PMTiles from object storage instead of the
GeoJSON samples.

## Status

Foundation only. Real outlines exist for Haryana (sample); every other state shows clearly labelled
placeholder shapes. Population figures are transcribed from the Census 2011 PCA and sum to the
official India total; Lok Sabha and assembly seat counts cite secondary sources that must be replaced
with the ECI orders before launch. See `docs/DATA_PLAN.md` for the open items.

## Licences of data used

- Constituency outlines: DataMeet-derived (CC BY 2.5 India) via datta07/INDIAN-SHAPEFILES.
- Census of India 2011 Primary Census Abstract.
- SHRUG (if used later): CC BY-NC-SA 4.0, **non-commercial only**.
