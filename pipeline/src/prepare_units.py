"""Build the basic building blocks ("units") for Haryana and their adjacency graph.

Inputs (see src/fetch_data.sh):
  - Village polygons, sub-district and district polygons, current AC/PC polygons
    (datta07/INDIAN-SHAPEFILES, Census-2011 coded).
  - Census 2011 PCA at town, village and ward level, 21 district workbooks (Census of India,
    censusindia.gov.in/nada catalog IDs 6260-6280), saved in data/census_pca_tv/.

Output: data/units.geojson, data/units_graph.json, data/current_ac.geojson, data/current_pc.geojson

POPULATION MODEL: villages whose census code matches a polygon get their REAL 2011
population and SC count (Census PCA town/village/ward tables, data/census_pca_tv/).
Whatever the census says about a tehsil that is NOT on a matched village polygon (all
urban wards, plus villages the shapefile lacks or leaves uncoded) is spread over that
tehsil's unmatched units (town / gap areas) in proportion to area. Tehsil totals, SC
totals and the state total are exact; the town-level spatial detail is still modelled.
"""
import json
import sys
from pathlib import Path

import geopandas as gpd
import networkx as nx
import pandas as pd
from shapely.geometry import box
from shapely.strtree import STRtree

RAW = Path(sys.argv[1] if len(sys.argv) > 1 else "/tmp/dl")
OUT = Path(__file__).resolve().parents[1] / "data"
CRS = 32643  # UTM 43N, metres
SHP = RAW / "INDIAN-SHAPEFILES/STATES/HARYANA"

# 2016 district Charkhi Dadri was part of Bhiwani in 2011; Nuh was "Mewat".
DIST_2011 = {"765": "081"}


def main():
    # --- census PCA (village / ward level), all 21 districts -----------------------
    import glob
    pca = pd.concat([pd.read_excel(f, dtype=str) for f in sorted(glob.glob(str(OUT / "census_pca_tv/*.xlsx")))],
                    ignore_index=True)
    for c in ["TOT_P", "P_SC", "P_ST"]:
        pca[c] = pca[c].astype(int)
    cv = pca[pca.Level == "VILLAGE"].set_index("Town/Village")[["Subdistt", "TOT_P", "P_SC", "P_ST"]]
    wards = pca[pca.Level == "WARD"].groupby("Subdistt")[["TOT_P", "P_SC", "P_ST"]].sum()
    rural = cv.groupby("Subdistt")[["TOT_P", "P_SC", "P_ST"]].sum()
    tot = rural.add(wards, fill_value=0)  # per-tehsil real totals
    check = pca[(pca.Level == "SUB-DISTRICT") & (pca.TRU == "Total")].set_index("Subdistt").TOT_P
    assert (tot.TOT_P == check.reindex(tot.index)).all(), "villages + wards do not equal tehsil totals"
    dist = pca[(pca.Level == "DISTRICT") & (pca.TRU == "Total")].set_index("District")[["Name", "TOT_P", "P_SC", "P_ST"]]
    dist = dist.assign(Name=dist.Name.str.strip())
    dist.to_csv(OUT / "district_pca_2011.csv")

    # --- sub-district polygons -------------------------------------------------
    sub = gpd.read_file(SHP / "HARYANA_SUBDISTRICTS.geojson").to_crs(CRS)
    sub["dt11"] = sub.dtcode11.replace(DIST_2011)
    sub = sub[["sdtcode11", "sdtname", "dt11", "geometry"]].rename(
        columns={"sdtcode11": "tehsil", "sdtname": "tehsil_name", "dt11": "district"})
    sub["tehsil_pop"] = sub.tehsil.map(tot.TOT_P)
    assert sub.tehsil_pop.notna().all()

    # --- village polygons, assigned to a tehsil by their representative point ---
    vil = gpd.read_file(SHP / "HARYANA_VILLAGES.geojson").to_crs(CRS)
    vil = vil[["vilcode11", "vilnam_soi", "geometry"]].rename(columns={"vilnam_soi": "name"})
    vil["geometry"] = vil.geometry.make_valid()
    pts = vil.copy()
    pts["geometry"] = vil.representative_point()
    j = gpd.sjoin(pts, sub[["tehsil", "geometry"]], how="left", predicate="within")
    j = j[~j.index.duplicated()]
    vil["tehsil"] = j.tehsil
    vil = vil[vil.tehsil.notna()]
    vil["kind"] = "village"

    # --- gaps: tehsil area not covered by any village polygon (towns, missing villages)
    gaps = []
    for t, row in sub.set_index("tehsil").iterrows():
        cover = vil[vil.tehsil == t].geometry.union_all().buffer(1)
        rest = row.geometry.difference(cover)
        for g in getattr(rest, "geoms", [rest]):
            if g.geom_type == "Polygon" and g.area > 0.2e6:  # drop slivers < 0.2 km2
                gaps.append({"vilcode11": "", "name": "unmapped area / town", "tehsil": t,
                             "kind": "gap", "geometry": g})
    gaps = gpd.GeoDataFrame(gaps, crs=CRS)
    units = pd.concat([vil, gaps], ignore_index=True)
    units = gpd.GeoDataFrame(units, crs=CRS)

    # --- population: real where a village polygon matches a census code ----------
    units["vilcode11"] = units.vilcode11.fillna("").str.strip()
    units["area_km2"] = units.area / 1e6
    hit = units.vilcode11.isin(cv.index)
    share = units.area_km2 / units.groupby("vilcode11").area_km2.transform("sum")  # duplicate codes
    for col, src in [("pop", "TOT_P"), ("sc_pop", "P_SC"), ("st_pop", "P_ST")]:
        units[col] = 0.0
        units.loc[hit, col] = units.loc[hit, "vilcode11"].map(cv[src]).values * share[hit].values
    units.loc[hit, "tehsil"] = units.loc[hit, "vilcode11"].map(cv.Subdistt).values  # census tehsil
    units["matched"] = hit
    # tehsil residual (wards + villages without a polygon) goes to its unmatched units, by area.
    # A tehsil whose polygons all matched (no town/gap unit) spreads it over all its units.
    has_pool = set(units.loc[~units.matched, "tehsil"])
    units["recv"] = ~units.matched | ~units.tehsil.isin(has_pool)
    for col, src in [("pop", "TOT_P"), ("sc_pop", "P_SC"), ("st_pop", "P_ST")]:
        resid = tot[src].sub(units.groupby("tehsil")[col].sum(), fill_value=0)
        pool = units[units.recv]
        w = pool.area_km2 / pool.groupby("tehsil").area_km2.transform("sum")
        units.loc[pool.index, col] = units.loc[pool.index, col].where(pool.matched, 0) + (pool.tehsil.map(resid) * w).values
    spread = sorted(t for t in tot.index if t not in has_pool)
    print("tehsils with no unmatched unit (residual spread over all units):", spread)
    units["tehsil_pop"] = units.tehsil.map(tot.TOT_P)
    units = units.merge(sub[["tehsil", "tehsil_name", "district"]], on="tehsil", how="left")
    print("matched villages:", int(hit.sum()), "of", int((units.kind == "village").sum()),
          "| pop on matched polygons:", round(units.loc[units.matched, "pop"].sum()),
          "| modelled residual:", round(units.loc[~units.matched, "pop"].sum()))
    units["district_name"] = units.district.map(dist.Name)

    # --- split oversize units (e.g. a big polygon covering a city) into grid cells
    # so no single unit is a large share of a seat. Uniform density => pop by area.
    CAP = 15000
    big = units[units["pop"] > CAP]
    pieces = []
    for _, r in big.iterrows():
        side = (r.geometry.area * CAP / r["pop"]) ** 0.5
        x0, y0, x1, y1 = r.geometry.bounds
        xs = [x0 + i * side for i in range(int((x1 - x0) / side) + 2)]
        ys = [y0 + i * side for i in range(int((y1 - y0) / side) + 2)]
        for x in xs:
            for y in ys:
                cell = r.geometry.intersection(box(x, y, x + side, y + side))
                for g in getattr(cell, "geoms", [cell]):
                    if g.geom_type == "Polygon" and g.area > 1e4:
                        d = r.to_dict()
                        f = g.area / r.geometry.area
                        d.update(geometry=g, kind=r.kind + "-cell", area_km2=g.area / 1e6,
                                 pop=r["pop"] * f, sc_pop=r.sc_pop * f, st_pop=r.st_pop * f)
                        pieces.append(d)
    units = pd.concat([units.drop(index=big.index), gpd.GeoDataFrame(pieces, crs=CRS)],
                      ignore_index=True)
    # renormalise so tehsil totals stay exact after dropping tiny cell slivers
    k = units.tehsil_pop / units.groupby("tehsil")["pop"].transform("sum")
    for c in ["pop", "sc_pop", "st_pop"]:
        units[c] = units[c] * k
    print(f"split {len(big)} oversize units into {len(pieces)} cells")
    units = gpd.GeoDataFrame(units, crs=CRS).reset_index(drop=True)
    units["uid"] = range(len(units))

    # --- adjacency (touching within 25 m, to absorb digitising gaps) -----------
    geoms = units.geometry.buffer(25).values
    tree = STRtree(geoms)
    G = nx.Graph()
    G.add_nodes_from(units.uid)
    for i, js in zip(*tree.query(geoms, predicate="intersects")):
        if i < js:
            G.add_edge(int(i), int(js))
    comps = list(nx.connected_components(G))
    print(f"units={len(units)} villages={len(vil)} gaps={len(gaps)} edges={G.number_of_edges()} "
          f"components={len(comps)}")
    # attach any island to its nearest neighbour so the graph is connected
    main_c = max(comps, key=len)
    for c in comps:
        if c is main_c:
            continue
        sub_u = units[units.uid.isin(c)]
        other = units[units.uid.isin(main_c)]
        nn = gpd.sjoin_nearest(sub_u[["uid", "geometry"]], other[["uid", "geometry"]])
        a, b = nn.iloc[0][["uid_left", "uid_right"]]
        G.add_edge(int(a), int(b))
        main_c = main_c | c
    assert nx.is_connected(G)

    real = units.loc[units.matched & ~units.tehsil.isin(spread), "pop"].sum()
    json.dump({"real_village_share_pct": round(real / units["pop"].sum() * 100, 1),
               "matched_villages": int(hit.sum()), "village_polygons": int((units.kind.str.startswith("village")).sum())},
              open(OUT / "data_quality.json", "w"))
    print("share of population sitting on a real matched village polygon:", round(real / units["pop"].sum() * 100, 1), "%")
    print("pop total", round(units["pop"].sum()), "SC share", units.sc_pop.sum() / units["pop"].sum())
    OUT.mkdir(exist_ok=True)
    keep = ["uid", "vilcode11", "name", "kind", "tehsil", "tehsil_name", "district",
            "district_name", "area_km2", "pop", "sc_pop", "st_pop", "geometry"]
    units[keep].to_crs(4326).to_file(OUT / "units.geojson", driver="GeoJSON")
    json.dump(nx.node_link_data(G, edges="edges"), open(OUT / "units_graph.json", "w"))
    for name, f in [("current_ac", "HARYANA_ASSEMBLY.geojson"), ("current_pc", "HARYANA_parliament.geojson")]:
        gpd.read_file(SHP / f).to_file(OUT / f"{name}.geojson", driver="GeoJSON")


if __name__ == "__main__":
    main()
