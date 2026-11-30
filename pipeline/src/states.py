"""Per-state configuration for the all-India run.

`census` is the 2011 census state code (Telangana was part of Andhra Pradesh, code 28, in 2011).
`folders` are the state folders in datta07/INDIAN-SHAPEFILES. Where a folder holds no village
polygons, sub-district polygons are used as building blocks instead and split into grid cells, which
is coarser: `units_from` records that for the method note.

Seat counts and 2011 population come from ../data/states.json, the same file the website reads.
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SITE_DATA = json.loads((ROOT.parent / "data" / "states.json").read_text())
SEATS = {s["code"]: s for s in SITE_DATA["states"]}

# code -> (census state code(s), shapefile folder(s))
CONFIG = {
    "JK": ("01", ["JAMMU & KASHMIR"]),
    "LA": ("01", ["LADAKH"]),
    "HP": ("02", ["HIMACHAL PRADESH"]),
    "PB": ("03", ["PUNJAB"]),
    "CH": ("04", ["CHANDIGARH"]),
    "UK": ("05", ["UTTARAKHAND"]),
    "HR": ("06", ["HARYANA"]),
    "DL": ("07", ["DELHI"]),
    "RJ": ("08", ["RAJASTHAN"]),
    "UP": ("09", ["UTTAR PRADESH"]),
    "BR": ("10", ["BIHAR"]),
    "SK": ("11", ["SIKKIM"]),
    "AR": ("12", ["ARUNACHAL PRADESH"]),
    "NL": ("13", ["NAGALAND"]),
    "MN": ("14", ["MANIPUR"]),
    "MZ": ("15", ["MIZORAM"]),
    "TR": ("16", ["TRIPURA"]),
    "ML": ("17", ["MEGHALAYA"]),
    "AS": ("18", ["ASSAM"]),
    "WB": ("19", ["WEST BENGAL"]),
    "JH": ("20", ["JHARKHAND"]),
    "OD": ("21", ["ORISSA"]),
    "CG": ("22", ["CHHATTISGARH"]),
    "MP": ("23", ["MADHYA PRADESH"]),
    "GJ": ("24", ["GUJARAT"]),
    "DN": ("25,26", ["DAMAN & DIU", "DADRA & NAGAR HAVELI"]),
    "MH": ("27", ["MAHARASHTRA"]),
    "AP": ("28", ["ANDHRA PRADESH"]),
    "TS": ("28", ["TELANGANA"]),
    "KA": ("29", ["KARNATAKA"]),
    "GA": ("30", ["GOA"]),
    "LD": ("31", ["LAKSHADWEEP"]),
    "KL": ("32", ["KERALA"]),
    "TN": ("33", ["TAMIL NADU"]),
    "PY": ("34", ["PUDUCHERRY"]),
    "AN": ("35", ["ANDAMAN & NICOBAR"]),
}

# Districts created after 2011 that the shapefiles code separately; mapped back to their 2011 parent.
DISTRICT_2011 = {
    "06": {"765": "081"},  # Charkhi Dadri -> Bhiwani (Haryana)
}


def state_codes():
    return list(CONFIG)


def config(code: str) -> dict:
    census, folders = CONFIG[code]
    s = SEATS[code]
    return {
        "code": code,
        "name": s["name"]["en"],
        "census_states": census.split(","),
        "folders": folders,
        "population2011": s["population2011"],
        "current_pc": s["lokSabha"],
        "current_ac": s["assembly"],
        "district_2011": DISTRICT_2011.get(census, {}),
    }
