# Haryana redistricting prototype: method, assumptions and limits

> **Illustrative simulation, not an official or predicted delimitation.** The Delimitation
> Commission will make the real boundaries. This prototype shows *one* defensible way
> to draw them so the method can be inspected, criticised and improved.

![Current vs simulated constituencies](outputs/haryana_current_vs_simulated.png)

## Why Haryana

- It is mid-sized: 90 Assembly seats (ACs) and 10 Lok Sabha seats (PCs) today. With a uniform 50% increase that becomes **135 ACs and 15 PCs**. Each PC still holds exactly 9 ACs, as it does today.
- Open data covers it well. There are Census-2011-coded village polygons (6,839), all 74 tehsils (sub-districts) with real 2011 population, 2011 district SC/ST counts, and today's AC and PC boundaries.
- It has a sizeable SC population (20.2%) and no Scheduled Tribes, so the reservation rule can be tested without the extra ST step.

## The rules the algorithm follows

| Rule | Where it comes from | How it is applied |
|---|---|---|
| Seats = current x 1.5 | The proposal described by the user | 90 → 135 ACs, 10 → 15 PCs |
| Equal population per seat | Delimitation Act 2002, s.9(1)(a); 2008 Commission used ±10% of state average for ACs | ACs end up within **±9.4%** of the state average (mean deviation 3.5%). PCs end up within **±7.1%**. |
| ACs inside districts | 2008 Commission guideline: ACs should not cross district lines | Seats are apportioned to the 21 districts of 2011 first. **No AC crosses a district line.** |
| PCs made of whole ACs | s.9(1)(b) | Each PC is exactly 9 whole, adjacent ACs |
| Contiguity | s.9(1)(e) "geographically compact areas" | Every AC and PC is one connected piece (enforced by the algorithm) |
| Compactness, physical features, admin units | s.9(1)(e) | The optimiser rewards short boundaries and keeping tehsils whole |
| SC/ST reservation | Arts. 330 and 332; s.9(1)(c)-(d) | SC seats = SC share x seats: **27 of 135 ACs** (17 of 90 today) and **3 of 15 PCs** (2 of 10 today). ST = 0. |

## Pipeline

1. **Building blocks** (`src/prepare_units.py`). Units are village polygons. Areas no village covers, such as towns and unmapped land, become extra "gap" units. Any unit holding more than 15,000 modelled people is cut into grid cells so no single unit is a big share of a seat. That gives 7,627 units, joined into an adjacency graph (two units are neighbours if they lie within 25 m of each other).
2. **Population** (see limits below). Each tehsil's **real 2011 total** is spread over its units in proportion to land area. Each unit's SC share is its district's **real 2011 SC share**.
3. **Seats per district.** The 135 ACs are first apportioned by largest remainder on 2011 district population. Single seats are then moved between districts while that lowers the worst district average deviation. For example, Palwal moves from 5 to 6 seats and Faridabad from 10 to 9.
4. **ACs inside each district** (`src/redistrict.py`). A random spanning-tree split (GerryChain `recursive_tree_part`) gives a contiguous plan with every AC within ±2.5% of the district average. A ReCom Markov chain then runs 1,500 steps, and the best plan it sees is kept. The score is the number of boundary edges (fewer means more compact) plus 4 x the number of extra tehsil splits.
5. **PCs.** The 135 ACs form their own graph. They are split into 15 connected groups of exactly 9 ACs and improved by 8,000 ReCom steps. The score is 100 x total population deviation + 2 x boundary edges + 6 x each extra district split across PCs.
6. **Reservation.** SC ACs are apportioned to districts by SC population. In each district the ACs with the highest SC share are reserved. SC PCs are the 3 PCs with the highest SC share.
7. **Numbering and names.** Seats are numbered north to south. Each AC is named after the tehsil that holds most of its people, and each PC after its largest district. These are placeholders only.

The run is deterministic: the seed is 2026, and re-running gives the same plan.

## Results (seed 2026)

| | Today | Simulated |
|---|---|---|
| ACs | 90 (17 SC) | 135 (27 SC) |
| AC max population deviation | n/a (2001 census) | ±9.4% |
| AC mean Polsby-Popper compactness | 0.318 | 0.323 |
| ACs crossing a district line | n/a | 0 |
| ACs lying entirely inside one tehsil | n/a | 49 of 135 |
| PCs | 10 (2 SC) | 15 (3 SC) |
| PC max population deviation | n/a | ±7.1% |
| PC mean Polsby-Popper compactness | 0.197 | 0.221 |

Full tables: `outputs/simulated_ac.csv`, `outputs/simulated_pc.csv`, `outputs/metrics.json`. Shapes: `outputs/simulated_ac.geojson` and `outputs/simulated_pc.geojson`. Village to seat lookup: `outputs/unit_assignment.csv`.

## Limits (read before publishing anything)

1. **Population inside a tehsil is modelled, not measured.** Village-level 2011 population tables (Census PCA "village directory") could not be downloaded from this environment, because only GitHub and PyPI were reachable. Spreading tehsil totals by area **understates cities and overstates the countryside inside a tehsil**. That mostly affects Gurgaon, Faridabad and other urban tehsils, where real seats would be geographically smaller. Tehsil and district totals are exact. **This is the first thing to fix:** join the Census 2011 village and town PCA on `vilcode11` and replace the `pop` column.
2. **SC shares are district-level.** Inside a district every AC has the same modelled SC share, so *which* ACs in a district get reserved is effectively arbitrary (ties are broken by population). The *number* of SC seats per district is meaningful. Village PCA would fix this too.
3. **Towns have no boundaries of their own.** They sit inside "gap" units or grid cells. Real delimitation never splits a municipal ward. This prototype can split a town, because ward polygons were not available.
4. **Districts as of 2011.** Charkhi Dadri (created 2016) is treated as part of Bhiwani. A real commission would probably use current districts.
5. **One plan out of many.** ReCom can produce thousands of equally valid plans. A public site should show this plan as *one example*, and ideally show the range, for example how often each village lands in an SC seat across 1,000 plans.
6. **The legislation is not final.** The uniform-50% rule and the use of the 2011 census are assumptions from the brief. They are not enacted law.

## Reproduce

```bash
pip install -r requirements.txt
src/fetch_data.sh /tmp/dl
python src/prepare_units.py /tmp/dl
python src/redistrict.py      # ~2.5 minutes
python src/make_maps.py
```

## Data sources and licences

- Village, tehsil, district and current AC/PC polygons: [datta07/INDIAN-SHAPEFILES](https://github.com/datta07/INDIAN-SHAPEFILES), which is Census-2011 coded.
- Tehsil 2011 population: [saketlab/censusindia](https://github.com/saketlab/censusindia), which is Census of India data via Jolad & Singh (2026), Harvard Dataverse.
- District 2011 Primary Census Abstract, including SC/ST: [pigshell/india-census-2011](https://github.com/pigshell/india-census-2011), scraped from censusindia.gov.in.
- Algorithm library: [GerryChain](https://github.com/mggg/GerryChain) (MGGG Redistricting Lab).

Check each source's licence before the public launch.
