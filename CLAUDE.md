# CLAUDE.md

Public, mass-audience website explaining India's proposed delimitation: today's Lok Sabha and
assembly constituencies, and an **illustrative** modelled redraw under a uniform +50% seat increase
per state (Lok Sabha 543 → 824 with round-half-up), drawn on Census 2011 population.

## Non-negotiable rules

1. **Every number needs a cited source.** Figures live in `data/states.json` (or pipeline outputs)
   with a source id from its `sources` block, and the Sources section on the site lists them. Do not
   hard-code a figure in a component or in copy without adding it to the data and its source. If a
   source is secondary or transcribed, say so in its `status` and `note`. `npm run check:data` and the
   tests must pass.
2. **Modelled outputs are labelled illustrative.** Anything produced by the model (projected seat
   counts, simulated boundaries, simulated seat names) must be visibly marked as an illustrative
   simulation, not official and not a prediction of the Delimitation Commission. The
   `IllustrativeNotice` in the locale layout is persistent on every page: do not remove it or make it
   dismissable. Projected map cards carry a "Simulation" tag; share text says "Illustrative, not official".
   Placeholder shapes (states without real outlines yet) must carry the "Placeholder" tag.
3. **SHRUG data is non-commercial only** (CC BY-NC-SA 4.0, Development Data Lab). It may be used
   while the site is free and ad-free. Do not add ads, sponsorship or paid features while SHRUG-derived
   data is in use without a DDL commercial licence, and keep any SHRUG-derived files share-alike and
   attributed. Prefer DataMeet (CC BY 2.5 India) and Census files where they suffice.
4. **Neutral design.** One accent colour (indelible-ink violet). Do not use party colours (saffron,
   green, blue, red) for data.
5. **English and Hindi ship together.** Every user-facing string goes in both `messages/en.json` and
   `messages/hi.json` (a test checks the keys match). Count people in thousand / lakh / crore.

## Stack

- Next.js (App Router) + TypeScript, static generation: `/[locale]` and `/[locale]/state/[code]`
  for 36 states/UTs x 2 languages.
- `next-intl` for English (`/en`) and Hindi (`/hi`); routing in `src/i18n/`, `src/proxy.ts`.
- MapLibre GL JS (loaded lazily, only on map views) with the `pmtiles` protocol. Data layout and
  modes in `src/lib/mapData.ts`; see `docs/DATA_PLAN.md`. The MapLibre worker is copied to
  `public/maplibre/` on install (`scripts/copy-maplibre-worker.mjs`).
- Fonts via `next/font` (self-hosted): Anek Latin/Devanagari for display, IBM Plex Sans (+Devanagari)
  for text, Plex Mono for labels.
- Seat model in `src/lib/model.ts` (pure, unit-tested). Placeholder shapes in `src/lib/placeholderShapes.ts`.
- Python pipeline in `pipeline/` (geopandas, GerryChain) draws the modelled boundaries for all 36
  states and UTs; `pipeline/src/build_web_data.py` turns its outputs into the web layers and writes
  `data/map-layers.json`, which the site reads to know which states have real maps. Never hand-edit
  `data/map-layers.json`, `data/model-summary.json` or anything under `public/data/sample/`: they
  are pipeline output. Re-run the pipeline instead (`pipeline/README.md`).

## Commands

```bash
npm install          # also copies the MapLibre worker
npm run dev          # http://localhost:3000/en
npm test             # vitest: model, data checks, en/hi key parity
npm run lint && npm run typecheck && npm run build
npm run check:data
```

## Design and mobile

Mobile first: one map at a time below 720px, sticky controls, 44px tap targets, tables behind every
chart, colour never the only signal. Keep first-load JS small; MapLibre must stay behind `next/dynamic`.
