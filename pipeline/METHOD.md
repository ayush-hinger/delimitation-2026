# Modelling India's proposed delimitation: method, assumptions and limits

> **Illustrative simulation, not an official or predicted delimitation.** The Delimitation
> Commission will draw the real boundaries. This pipeline shows *one* defensible way to draw them,
> for every state and union territory, so the method can be inspected, criticised and improved.

## What it models

The proposal in front of Parliament raises every state's seats by half and freezes each state's
share of the Lok Sabha. So the only question left is where the lines inside a state fall. For each
state the pipeline:

1. takes today's seat counts from `data/states.json` (the same file the website reads),
2. multiplies them by 1.5 and rounds half up (the bill does not state a rounding rule),
3. draws that many assembly seats from Census 2011 population, inside 2011 district lines, and
4. groups whole assembly seats into Lok Sabha seats.

Across the country that is **543 → 824 Lok Sabha seats** and **4,123 → 6,185 assembly seats**,
both inside the caps of 850 and 650 in the bill.

## The rules the algorithm follows

| Rule | Where it comes from | How it is applied |
|---|---|---|
| Seats = current x 1.5 | The bill, as reported | Rounded half up, per state, for both houses |
| Equal population per seat | Delimitation Act 2002, s.9(1)(a); the 2008 Commission used ±10% of the state average | Seats are balanced inside each district to ±2.5% of that district's average, relaxed step by step only where no balanced plan exists |
| Seats inside districts | 2008 Commission guideline | No assembly seat crosses a 2011 district line, except that a district whose whole-seat average cannot get within 9% of the state average (small districts with 2 to 4 seats, or too small for one seat) is paired with its smallest neighbour and the seats re-apportioned. The 2008 Commission also crossed district lines where it had to |
| Lok Sabha seats made of whole assembly seats | s.9(1)(b) | Assembly seats are drawn first, then grouped |
| Contiguity | s.9(1)(e) | Every seat is one connected piece, enforced by the algorithm |
| Compactness, physical features, admin units | s.9(1)(e) | The optimiser rewards short boundaries and keeping tehsils whole |
| SC/ST reservation | Arts. 330 and 332; s.9(1)(c)-(d) | ST seats then SC seats = share of state population x seats, apportioned to districts by SC/ST population and placed on the seats with the highest share. A seat is reserved for one or neither |

## Pipeline

Run `src/run_all.sh` (all states, three at a time) or `python src/run_state.py <CODE>`.

1. **Building blocks** (`src/build_units.py`). Units are Census-2011 village polygons where the
   open data has them, and sub-district (tehsil) polygons where it does not. Area inside a tehsil
   that no village polygon covers (towns, missing villages) becomes a "gap" unit. A unit holding
   more than one twelfth of a seat is cut into grid cells; where a state has far more polygons than
   it needs, neighbouring villages inside one tehsil are merged into blocks of about that size.
   Blocks never cross a tehsil. Units within 25 m of each other are neighbours, and islands are
   attached to the nearest unit so the graph is connected.
2. **Population** (`src/census.py`). Every village polygon whose census code matches a Census 2011
   PCA village row gets that row's real total, SC and ST counts. Whatever the census says about a
   tehsil that is not on a matched polygon (urban wards, unmatched villages) is spread over that
   tehsil's other units in proportion to area. **Tehsil, district and state totals are exact; the
   detail inside a tehsil is partly modelled.** Each state's `metrics.json` reports the share of its
   people sitting on a real matched village polygon.
3. **Seats per district.** Largest-remainder apportionment on 2011 district population, then single
   seats are moved between districts while that lowers the worst district-average deviation.
4. **Assembly seats** (`src/run_state.py`). Inside each district a random spanning-tree split
   (GerryChain `recursive_tree_part`) gives a contiguous, balanced plan; a ReCom Markov chain of
   1,500 steps then improves it. The score is the number of boundary edges (fewer is more compact)
   plus 4 x the number of extra tehsil splits.
5. **Lok Sabha seats.** The assembly seats form their own graph and are split into contiguous,
   population-balanced groups by 4,000 ReCom steps. The score is 100 x total population deviation
   plus 2 x boundary edges plus 6 x each extra district split. Union territories with no assembly
   get their Lok Sabha seats drawn straight from the units.
6. **Reservation.** As in the table above.
7. **Numbering and names.** Seats are numbered north to south. Each assembly seat is named after
   the tehsil holding most of its people and each Lok Sabha seat after its largest district.
   **These names are placeholders.**

Every run is deterministic: the seed is 2026.

## Outputs

Per state, in `outputs/states/<CODE>/`: `metrics.json`, `simulated_ac.csv`, `simulated_pc.csv`,
`simulated_ac.geojson`, `simulated_pc.geojson` and today's `current_ac.geojson` /
`current_pc.geojson`. `src/summarise.py` collects them into `outputs/all_india.json` and
`../data/model-summary.json`. `src/build_web_data.py` writes the simplified layers the website
reads into `../public/data/sample/<code>/` and records what exists in `../data/map-layers.json`.

`outputs/haryana_current_vs_simulated.png` is a worked example: Haryana's 90 assembly seats today
next to the 135 the model draws.

## Limits (read before publishing anything)

1. **Twelve states and union territories have no open village outlines.** Maharashtra, Himachal
   Pradesh, Jammu and Kashmir, Ladakh, Sikkim, Arunachal Pradesh, Nagaland, Manipur, Mizoram,
   Meghalaya, Dadra and Nagar Haveli and Daman and Diu are drawn from tehsil blocks instead, which
   is coarser: a seat boundary there follows a grid cell, not a village. The website says so on
   those states. Each state's `metrics.json` records `units_from`.
2. **Population inside a tehsil is partly modelled.** Urban wards have no polygons anywhere, so
   town population is spread by area. That understates dense neighbourhoods and overstates empty
   land inside the same tehsil. Fixing it needs ward boundaries, which are not openly published.
3. **Towns can be split.** Real delimitation never splits a municipal ward; this pipeline can,
   because ward polygons are missing.
4. **Districts as of 2011.** Districts created since (Charkhi Dadri, and many others) are treated
   as part of their 2011 parent. A real commission would use today's districts.
5. **One plan out of many.** ReCom can produce thousands of equally valid plans. The site shows
   this plan as *one example*. Showing the range across many plans would be better.
6. **The legislation is not final.** The uniform +50% rule, the use of the 2011 census and the
   rounding rule are assumptions. They are not enacted law.
7. **Current boundaries carry their source's errors.** Assam (2023) and Jammu and Kashmir (2022)
   were redrawn after the source layers were made, and Arunachal, Manipur, Nagaland and Jharkhand
   never received 2008 orders. Those states' "today" maps need replacing with ECI exports.

## Reproduce

```bash
pip install -r requirements.txt
src/fetch_data.sh /tmp/dl           # state shapefiles from GitHub
python src/fetch_census.py          # Census 2011 PCA workbooks for all 640 districts
./src/run_all.sh                    # every state, three at a time
python src/summarise.py
python src/build_web_data.py
```

## Data sources and licences

- Village, tehsil, district and current assembly/parliament polygons:
  [datta07/INDIAN-SHAPEFILES](https://github.com/datta07/INDIAN-SHAPEFILES), Census-2011 coded and
  derived from DataMeet / Survey of India layers.
- Population, SC and ST counts: Census of India 2011, Primary Census Abstract at town, village and
  ward level, from the [Census NADA catalogue](https://censusindia.gov.in/nada/index.php/catalog),
  one workbook per district.
- Algorithm library: [GerryChain](https://github.com/mggg/GerryChain) (MGGG Redistricting Lab).

Check each source's licence before the public launch.


## Results of the all-states run (illustrative)

- 36 of 36 states and UTs modelled: Lok Sabha 543 -> 824, assembly 4123 -> 6188 seats (uniform x1.5, round half up). Current assembly counts come from the secondary source in `data/states.json`, not ECI orders.
- 25 states are drawn from village polygons and 11 from sub-district polygons only (coarser, flagged on the site).
- Seats more than 10% from their state average: 54 assembly and 43 Lok Sabha seats. Worst state maximum, by state: AS 64%, PY 37%, CG 34%, TN 21%, LD 19%, UK 18%, AN 18%, GJ 16%, UP 16%, BR 15%, OD 12%, AP 12%, TS 12%, RJ 12%, PB 11%, JH 10%, AR 10%.
- Known causes: islands and far enclaves (Andaman and Nicobar, Lakshadweep, Puducherry), districts that cannot be split into whole seats, and states where the map data leaves disconnected pieces. These are shown as produced, not tuned away.
