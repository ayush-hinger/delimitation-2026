"""Build the building blocks ("units") and adjacency graph for one state.

Units are Census-2011 village polygons where the state has them, and sub-district (tehsil)
polygons where it does not. Area a village polygon does not cover inside a tehsil (towns,
missing villages) becomes a "gap" unit. Any unit holding more than `cap` people is cut into
grid cells so no unit is a large share of a seat.

Population: each village polygon whose census code matches a Census 2011 PCA village row gets
that row's real total, SC and ST counts. Whatever the PCA says about a tehsil that is not on a
matched polygon (urban wards, unmatched or uncoded villages) is spread over that tehsil's other
units in proportion to area. Tehsil, district and state totals are therefore exact; the detail
inside a tehsil is partly modelled.
"""
import networkx as nx
import geopandas as gpd
import pandas as pd
from shapely.geometry import box
from shapely.strtree import STRtree

from common import CRS


def _grid_split(units: gpd.GeoDataFrame, cap: float) -> gpd.GeoDataFrame:
    big = units[units["pop"] > cap]
    if big.empty:
        return units
    pieces = []
    for _, r in big.iterrows():
        side = max((r.geometry.area * cap / r["pop"]) ** 0.5, 150.0)
        x0, y0, x1, y1 = r.geometry.bounds
        nx_, ny_ = int((x1 - x0) / side) + 2, int((y1 - y0) / side) + 2
        for i in range(nx_):
            for j in range(ny_):
                cell = r.geometry.intersection(box(x0 + i * side, y0 + j * side,
                                                   x0 + (i + 1) * side, y0 + (j + 1) * side))
                for g in getattr(cell, "geoms", [cell]):
                    if g.geom_type == "Polygon" and g.area > 1e4:
                        d = r.to_dict()
                        f = g.area / r.geometry.area
                        d.update(geometry=g, kind=str(r.kind) + "-cell", area_km2=g.area / 1e6,
                                 pop=r["pop"] * f, sc_pop=r.sc_pop * f, st_pop=r.st_pop * f)
                        pieces.append(d)
    out = pd.concat([units.drop(index=big.index), gpd.GeoDataFrame(pieces, crs=units.crs)], ignore_index=True)
    out = gpd.GeoDataFrame(out, crs=units.crs)
    # renormalise so tehsil totals stay exact after dropping tiny slivers
    k = out.tehsil_pop / out.groupby("tehsil")["pop"].transform("sum")
    for c in ["pop", "sc_pop", "st_pop"]:
        out[c] = out[c] * k.fillna(1.0)
    print(f"  split {len(big)} oversize units into {len(pieces)} cells")
    return out


def _adjacency(units: gpd.GeoDataFrame) -> nx.Graph:
    """Units touching within 25 m are neighbours, which absorbs digitising gaps."""
    geoms = units.geometry.buffer(25).values
    tree = STRtree(geoms)
    G = nx.Graph()
    G.add_nodes_from(units.uid)
    ids = units.uid.values
    for i, j in zip(*tree.query(geoms, predicate="intersects")):
        if i < j:
            G.add_edge(int(ids[i]), int(ids[j]))
    return G


def _connect_islands(units: gpd.GeoDataFrame, G: nx.Graph) -> nx.Graph:
    comps = list(nx.connected_components(G))
    main_c = max(comps, key=len)
    for c in comps:
        if c is main_c:
            continue
        nn = gpd.sjoin_nearest(units[units.uid.isin(c)][["uid", "geometry"]],
                               units[units.uid.isin(main_c)][["uid", "geometry"]])
        a, b = nn.iloc[0][["uid_left", "uid_right"]]
        G.add_edge(int(a), int(b), artificial=True)  # a bridge, not a real shared border
        main_c = main_c | c
    assert nx.is_connected(G)
    return G


def _cluster_small(units: gpd.GeoDataFrame, G: nx.Graph, target: float, log=print) -> gpd.GeoDataFrame:
    """Merge neighbouring villages inside a tehsil until each block holds about `target` people.

    A state with far more village polygons than it needs (Uttar Pradesh has 101,753) is slow to
    draw and no more accurate for it: seats need blocks that are small next to a seat, not the
    smallest unit the survey recorded. Blocks never cross a tehsil, so tehsil, district and state
    totals stay exact.
    """
    pop = units.set_index("uid")["pop"].to_dict()
    label, next_id = {}, 0
    for tehsil, idx in units.groupby("tehsil").groups.items():
        nodes = set(units.loc[idx, "uid"])
        H = G.subgraph(nodes)
        left = set(nodes)
        while left:
            start = min(left, key=lambda n: pop[n])
            block, total, frontier = {start}, pop[start], set(H.neighbors(start)) & left
            left.discard(start)
            while total < target and frontier:
                n = min(frontier, key=lambda n: pop[n])
                frontier.discard(n)
                if n not in left:
                    continue
                block.add(n)
                left.discard(n)
                total += pop[n]
                frontier |= (set(H.neighbors(n)) & left)
            for n in block:
                label[n] = next_id
            next_id += 1
    units = units.copy()
    units["block"] = units.uid.map(label)
    keep_name = units.sort_values("pop").groupby("block").tail(1).set_index("block").name
    out = units.dissolve("block", aggfunc={"pop": "sum", "sc_pop": "sum", "st_pop": "sum",
                                           "area_km2": "sum", "tehsil": "first", "tehsil_name": "first",
                                           "district": "first", "district_name": "first",
                                           "tehsil_pop": "first", "matched": "any", "kind": "first"})
    out["name"] = keep_name
    out["vilcode11"] = ""
    out = out.reset_index(drop=True)
    out["uid"] = range(len(out))
    log(f"  merged {len(units)} units into {len(out)} blocks of about {target:,.0f} people")
    return gpd.GeoDataFrame(out, crs=units.crs)


def build_units(sub: gpd.GeoDataFrame, vil: gpd.GeoDataFrame | None, pca: dict, cap: float,
                max_units: int = 9000, log=print) -> tuple[gpd.GeoDataFrame, nx.Graph, dict]:
    """sub: tehsil polygons with tehsil/tehsil_name/district columns. vil: village polygons or None.
    pca: {"village": DataFrame indexed by village code, "tehsil": DataFrame indexed by tehsil code}."""
    cv, tot = pca["village"], pca["tehsil"]
    sub = sub.copy()
    sub["tehsil_pop"] = sub.tehsil.map(tot.TOT_P)
    missing = sub[sub.tehsil_pop.isna()]
    if len(missing):
        log(f"  WARNING: {len(missing)} tehsil polygons have no census row; dropped")
        sub = sub[sub.tehsil_pop.notna()]

    if vil is not None and len(vil):
        vil = vil.copy()
        vil["geometry"] = vil.geometry.make_valid()
        vil = vil[vil.geometry.notna() & ~vil.geometry.is_empty]
        if "tehsil" not in vil or vil.tehsil.isna().any():
            pts = vil.copy()
            pts["geometry"] = vil.representative_point()
            j = gpd.sjoin(pts, sub[["tehsil", "geometry"]], how="left", predicate="within")
            vil["tehsil"] = j[~j.index.duplicated()].tehsil
        vil = vil[vil.tehsil.isin(set(sub.tehsil))]
        vil["kind"] = "village"
        # gaps: tehsil area no village polygon covers
        gaps = []
        by_t = dict(list(vil.groupby("tehsil")))
        for t, row in sub.set_index("tehsil").iterrows():
            g_t = by_t.get(t)
            rest = row.geometry if g_t is None else row.geometry.difference(g_t.geometry.union_all().buffer(1))
            for g in getattr(rest, "geoms", [rest]):
                if g.geom_type == "Polygon" and g.area > 0.2e6:
                    gaps.append({"vilcode11": "", "name": "unmapped area / town", "tehsil": t,
                                 "kind": "gap", "geometry": g})
        gaps = gpd.GeoDataFrame(gaps, crs=sub.crs) if gaps else gpd.GeoDataFrame(
            {"vilcode11": [], "name": [], "tehsil": [], "kind": []}, geometry=[], crs=sub.crs)
        units = gpd.GeoDataFrame(pd.concat([vil, gaps], ignore_index=True), crs=sub.crs)
        units_from = "village polygons"
    else:
        units = sub[["tehsil", "geometry"]].copy()
        units["vilcode11"] = ""
        units["name"] = sub.tehsil_name.values
        units["kind"] = "tehsil"
        units_from = "sub-district (tehsil) polygons: this state has no village polygons"

    units["vilcode11"] = units.vilcode11.fillna("").astype(str).str.strip()
    units["area_km2"] = units.area / 1e6
    hit = units.vilcode11.isin(cv.index) & (units.vilcode11 != "")
    share = units.area_km2 / units.groupby("vilcode11").area_km2.transform("sum")  # duplicate codes
    for col, src in [("pop", "TOT_P"), ("sc_pop", "P_SC"), ("st_pop", "P_ST")]:
        units[col] = 0.0
        if hit.any():
            units.loc[hit, col] = units.loc[hit, "vilcode11"].map(cv[src]).values * share[hit].values
    if hit.any():  # trust the census tehsil of a matched village over the polygon's
        units.loc[hit, "tehsil"] = units.loc[hit, "vilcode11"].map(cv.Subdistt).values
    units = units[units.tehsil.isin(set(sub.tehsil))]
    units["matched"] = hit.reindex(units.index, fill_value=False)

    # tehsil residual (wards, unmatched villages) -> that tehsil's unmatched units, by area
    has_pool = set(units.loc[~units.matched, "tehsil"])
    units["recv"] = ~units.matched | ~units.tehsil.isin(has_pool)
    for col, src in [("pop", "TOT_P"), ("sc_pop", "P_SC"), ("st_pop", "P_ST")]:
        resid = tot[src].reindex(sorted(set(units.tehsil))).fillna(0) - units.groupby("tehsil")[col].sum()
        pool = units[units.recv]
        w = pool.area_km2 / pool.groupby("tehsil").area_km2.transform("sum")
        units.loc[pool.index, col] = units.loc[pool.index, col].where(pool.matched, 0) + \
            (pool.tehsil.map(resid).fillna(0) * w).values
    spread = sorted(t for t in tot.index if t in set(units.tehsil) and t not in has_pool)
    units["pop"] = units["pop"].clip(lower=0)
    units["tehsil_pop"] = units.tehsil.map(tot.TOT_P)
    units = units.merge(sub[["tehsil", "tehsil_name", "district", "district_name"]], on="tehsil", how="left")
    units = _grid_split(gpd.GeoDataFrame(units, crs=sub.crs), cap).reset_index(drop=True)
    units["uid"] = range(len(units))
    raw_units = len(units)
    G = _adjacency(units)
    merged_to = None
    if len(units) > max_units:
        # Blocks are grown from units that are already under `cap`, and a block stops as soon as it
        # reaches the target, so no block is far above it: do not grid-split again, which would
        # undo the merge.
        # Aim a little under `cap`: a block overshoots by at most its last member, so this lands
        # the state near UNITS_PER_SEAT blocks per seat rather than well under it.
        units = _cluster_small(units, G, cap * 0.75, log).reset_index(drop=True)
        units["uid"] = range(len(units))
        merged_to = len(units)
        G = _adjacency(units)
    G = _connect_islands(units, G)

    real = units.loc[units.matched & ~units.tehsil.isin(spread), "pop"].sum()
    quality = {
        "units_from": units_from,
        "units": int(len(units)),
        "raw_units": int(raw_units),
        "merged_into_blocks": merged_to,
        "matched_village_polygons": int(units.matched.sum()),
        "real_village_share_pct": round(float(real / units["pop"].sum() * 100), 1),
        "tehsils": int(units.tehsil.nunique()),
        "tehsils_spread_by_area": len(spread),
    }
    log(f"  units={len(units)} edges={G.number_of_edges()} "
        f"pop on real matched polygons={quality['real_village_share_pct']}%")
    return units, G, quality
