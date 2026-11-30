"""Census 2011 Primary Census Abstract at town / village / ward level (PCA TV).

The Census NADA catalogue publishes one workbook per district, at
censusindia.gov.in/nada/index.php/catalog/<id>, named DDW_PCA<SS><DD>_2011_MDDS with UI.xlsx
where SS is the 2011 state code and DD the district code. `fetch_census.py` builds the index of
catalog ids and downloads them into data/census_pca_tv/.

Only Haryana's 21 workbooks are committed; the rest are downloaded on demand.
"""
import glob
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
PCA_DIR = ROOT / "data" / "census_pca_tv"
NEEDED = ["State", "District", "Subdistt", "Town/Village", "Level", "Name", "TRU", "TOT_P", "P_SC", "P_ST"]


def workbooks(state_codes: list[str]) -> list[str]:
    out = []
    for ss in state_codes:
        out += sorted(glob.glob(str(PCA_DIR / f"DDW_PCA{ss}*_2011_MDDS*.xlsx")))
    return out


def load(state_codes: list[str], districts: set[str] | None = None) -> dict:
    """Read the PCA workbooks for these census states.

    districts: keep only these 3-digit 2011 district codes (used to split Andhra Pradesh from
    Telangana and Jammu and Kashmir from Ladakh, which shared a state code in 2011).
    Returns village rows indexed by village code, tehsil totals and district totals.
    """
    files = workbooks(state_codes)
    if not files:
        raise FileNotFoundError(f"no PCA workbooks for census state(s) {state_codes} in {PCA_DIR}")
    frames = []
    for f in files:
        df = pd.read_excel(f, dtype=str)
        frames.append(df[[c for c in NEEDED if c in df.columns]])
    pca = pd.concat(frames, ignore_index=True)
    for c in ["TOT_P", "P_SC", "P_ST"]:
        pca[c] = pd.to_numeric(pca[c], errors="coerce").fillna(0).astype(int)
    for c in ["District", "Subdistt", "Town/Village"]:
        pca[c] = pca[c].astype(str).str.strip()
    if districts is not None:
        pca = pca[pca.District.isin(districts)]
    village = pca[pca.Level == "VILLAGE"].drop_duplicates("Town/Village").set_index("Town/Village")[
        ["Subdistt", "TOT_P", "P_SC", "P_ST"]]
    tehsil = pca[(pca.Level == "SUB-DISTRICT") & (pca.TRU == "Total")].drop_duplicates("Subdistt") \
        .set_index("Subdistt")[["Name", "TOT_P", "P_SC", "P_ST"]]
    district = pca[(pca.Level == "DISTRICT") & (pca.TRU == "Total")].drop_duplicates("District") \
        .set_index("District")[["Name", "TOT_P", "P_SC", "P_ST"]]
    return {"village": village, "tehsil": tehsil, "district": district, "files": len(files)}
