# Haryana redistricting prototype: method, assumptions and limits

> **Illustrative simulation, not an official or predicted delimitation.** The Delimitation
> Commission will make the real boundaries. This prototype shows *one* defensible way
> to draw them so the method can be inspected, criticised and improved.

![Current vs simulated constituencies](outputs/haryana_current_vs_simulated.png)

## Why Haryana

- It is mid-sized: 90 Assembly seats (ACs) and 10 Lok Sabha seats (PCs) today. With a uniform 50% increase that becomes **135 ACs and 15 PCs**. Each PC still holds exactly 9 ACs, as it does today.
- Open data covers it well. There are Census-2011-coded village polygons (6,839), the Census 2011 town, village and ward population tables for all 21 districts, and today's AC and PC boundaries.
- It has a sizeable SC population (20.2%) and no Scheduled Tribes, so the reservation rule can be tested without the extra ST step.

## The rules the algorithm follows

| Rule | Where it comes from | How it is applied |
|---|---|---|
| Seats = current x 1.5 | The proposal described by the user | 90 → 135 ACs, 10 → 15 PCs |
| Equal population per seat | Delimitation Act 2002, s.9(1)(a); 2008 Commission used ±10% of state average for ACs | ACs end up within **±9.7%** of the state average (mean deviation 3.6%). PCs end up within **±7.1%**. |
| ACs inside districts | 2008 Commission guideline: ACs should not cross district lines | Seats are apportioned to the 21 districts of 2011 first. **No AC crosses a district line.** |
| PCs made of whole ACs | s.9(1)(b) | Each PC is exactly 9 whole, adjacent ACs |
| Contiguity | s.9(1)(e) "geographically compact areas" | Every AC and PC is one connected piece (enforced by the algorithm) |
| Compactness, physical features, admin units | s.9(1)(e) | The optimiser rewards short boundaries and keeping tehsils whole |
| SC/ST reservation | Arts. 330 and 332; s.9(1)(c)-(d) | SC seats = SC share x seats: **27 of 135 ACs** (17 of 90 today) and **3 of 15 PCs** (2 of 10 today). ST = 0. |

## Pipeline

1. **Building blocks** (`src/prepare_units.py`). Units are village polygons. Areas no village covers, such as towns and unmapped land, become extra "gap" units. Any unit holding more than 15,000 people is cut into grid cells so no single unit is a big share of a seat. That gives 8,090 units, joined into an adjacency graph (two units are neighbours if they lie within 25 m of each other).
2. **Population** (see limits below). A village polygon whose census code matches gets its **real 2011 population and SC count** (6,399 of 6,836 polygons, about 60% of people). Everything else the census reports for a tehsil, mainly all urban wards plus villages the shapefile lacks, is spread over that tehsil's unmatched town and gap units by area. Villages plus wards add up **exactly** to all 74 tehsil totals, the district totals and the state SC total.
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
| AC max population deviation | n/a (2001 census) | ±9.7% |
| AC mean Polsby-Popper compactness | 0.318 | 0.305 |
| ACs crossing a district line | n/a | 0 |
| ACs lying entirely inside one tehsil | n/a | 51 of 135 |
| PCs | 10 (2 SC) | 15 (3 SC) |
| PC max population deviation | n/a | ±7.1% |
| PC mean Polsby-Popper compactness | 0.197 | 0.212 |

Full tables: `outputs/simulated_ac.csv`, `outputs/simulated_pc.csv`, `outputs/metrics.json`. Shapes: `outputs/simulated_ac.geojson` and `outputs/simulated_pc.geojson`. Village to seat lookup: `outputs/unit_assignment.csv`.

## Limits (read before publishing anything)

1. **City populations are placed by area, not by ward.** Village counts are real, but the census ward tables have no ward polygons. The 8.8 million urban people (Faridabad, Gurgaon, Rohtak and others) and some unmatched villages (about 40% of the state's population) are spread by land area over each tehsil's town and gap units. That blurs where inside a city the people live, which matters most for the Faridabad and Gurgaon seats. Totals are exact for every tehsil and district. Ward polygons (for example from municipal sources) would fix this.
2. **SC counts follow the same split.** Real village SC counts are used where villages match. Urban SC counts are spread like urban population, so *which* city seats are reserved is approximate. The *number* of SC seats per district is sound.
3. **Towns can be split.** They sit inside "gap" units or grid cells, and real delimitation avoids splitting a municipal ward.
3b. **Faridabad needed a looser tolerance.** One district (Faridabad) could not be balanced at ±2.5% around its district average, so it uses ±3%. The state-wide worst case is still within ±10%.
4. **Districts as of 2011.** Charkhi Dadri (created 2016) is treated as part of Bhiwani. A real commission would probably use current districts.
5. **One plan out of many.** ReCom can produce thousands of equally valid plans. A public site should show this plan as *one example*, and ideally show the range, for example how often each village lands in an SC seat across 1,000 plans.
6. **The legislation is not final.** The uniform-50% rule and the use of the 2011 census are assumptions from the brief. They are not enacted law.

## Reproduce

```bash
pip install -r requirements.txt
src/fetch_data.sh /tmp/dl   # boundary polygons; census workbooks are already in data/census_pca_tv/
python src/prepare_units.py /tmp/dl
python src/redistrict.py      # ~3 minutes
python src/make_maps.py
```

## Data sources and licences

- Village, tehsil, district and current AC/PC polygons: [datta07/INDIAN-SHAPEFILES](https://github.com/datta07/INDIAN-SHAPEFILES), which is Census-2011 coded.
- Census 2011 Primary Census Abstract at town, village and ward level, 21 Haryana district workbooks: [Census of India data catalogue](https://censusindia.gov.in/nada/index.php/catalog), entries 6260 to 6280. Stored in `data/census_pca_tv/`.
- Algorithm library: [GerryChain](https://github.com/mggg/GerryChain) (MGGG Redistricting Lab).

Check each source's licence before the public launch.
