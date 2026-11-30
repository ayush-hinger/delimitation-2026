"""Draw an ILLUSTRATIVE constituency plan for one state under a uniform +50% seat increase.

ILLUSTRATIVE SIMULATION - NOT AN OFFICIAL OR PREDICTED DELIMITATION.

    python src/run_state.py HR [--shp /path/to/INDIAN-SHAPEFILES]

Stages (see METHOD.md):
 1 Seats        assembly and Lok Sabha seats x1.5, rounded half up (counts from ../data/states.json).
 2 ACs/district largest-remainder apportionment on 2011 district population, then single seats are
                moved between districts while that lowers the worst district-average deviation.
 3 ACs          inside each district: a spanning-tree seed (GerryChain recursive_tree_part) and a
                ReCom chain that keeps population balance and improves compactness and whole tehsils.
                No AC crosses a 2011 district line.
 4 PCs          ACs are grouped into contiguous, population-balanced Lok Sabha seats of whole ACs.
                Where a state has no assembly, PCs are drawn from the units directly.
 5 Reservation  ST seats then SC seats in proportion to population (Arts. 330, 332; Act s.9(1)(c),(d)).

Outputs per state, under outputs/states/<code>/: metrics.json, simulated_ac.csv, simulated_pc.csv,
simulated_ac.geojson, simulated_pc.geojson, current_ac.geojson, current_pc.geojson.
"""
import argparse
import json
import warnings
import random
import sys
import time
import traceback
from pathlib import Path

import geopandas as gpd
import networkx as nx
import numpy as np
import pandas as pd
from gerrychain import Graph, Partition
from gerrychain.constraints import contiguous
from gerrychain.proposals import recom
from gerrychain.tree import recursive_tree_part
from gerrychain.updaters import Tally, cut_edges

warnings.filterwarnings("ignore", category=DeprecationWarning)
warnings.filterwarnings("ignore", message=".*balanced cut.*")

sys.path.insert(0, str(Path(__file__).resolve().parent))
import census
from build_units import build_units
from common import CRS, best_of_chain, connect, fill_holes, largest_remainder, polsby_popper
from states import config

ROOT = Path(__file__).resolve().parents[1]
SEED = 2026
UPLIFT = 1.5
AC_TOL = 0.025        # AC population within +/-2.5% of its district average
PC_TOL = 0.05         # PC population within +/-5% of the state ideal
AC_STEPS, PC_STEPS = 1500, 4000
TEHSIL_W, DIST_W = 4.0, 6.0
UNITS_PER_SEAT = 12
SEED_ATTEMPTS = 3
DISTRICT_BAND = 0.09  # a district whose best seat average is further than this from the state ideal is paired
MERGE_SHARE = 0.75    # a district with fewer people than this share of one average seat is paired   # target units per seat; sets the grid-split cap
FOLD_NEAR = 2.6   # a piece worth fewer seats than this is folded into a near neighbour
NEAR_M = 40000    # metres: how near counts as near
ROMAN = "I II III IV V VI VII VIII IX X XI XII XIII XIV XV XVI XVII XVIII XIX XX XXI XXII".split()
NOTE = "ILLUSTRATIVE SIMULATION - not official"


def apportion_seats(pops: pd.Series, k: int) -> pd.Series:
    """Whole seats per group (at least one each): largest remainder, then single seats are moved
    between groups while that lowers the worst deviation of any group's seat average."""
    ideal = pops.sum() / k
    seats = largest_remainder(pops, k, minimum=1)

    def worst(x):
        return (pops / x / ideal - 1).abs().max()

    while True:
        best = seats
        for a in seats.index:
            for b in seats.index:
                if a == b or seats[b] <= 1:
                    continue
                t = seats.copy()
                t[a] += 1
                t[b] -= 1
                if worst(t) < worst(best) - 1e-9:
                    best = t
        if best is seats:
            return seats
        seats = best


def uplift(n: int) -> int:
    return int(np.floor(n * UPLIFT + 0.5))  # round half up


def read_layers(shp: Path, cfg: dict, log=print):
    """Read sub-district, village and current AC/PC layers for the state's shapefile folders."""
    def lower(g):
        # Field-name case differs between state folders in the source repo.
        return g.rename(columns={c: c.lower() for c in g.columns if c != g.geometry.name})

    sub, vil, cur_ac, cur_pc, state_poly = [], [], [], [], []
    for folder in cfg["folders"]:
        d = shp / "STATES" / folder
        files = {p.name.upper(): p for p in d.glob("*.geojson")}

        def pick(suffix):
            for k, p in files.items():
                if k.endswith(suffix):
                    return p
            return None

        p = pick("_SUBDISTRICTS.GEOJSON")
        if p is None:
            raise FileNotFoundError(f"{folder}: no sub-district polygons")
        sub.append(lower(gpd.read_file(p)))
        for target, suffix in [(vil, "_VILLAGES.GEOJSON"), (cur_ac, "_ASSEMBLY.GEOJSON"),
                               (cur_pc, "_PARLIAMENT.GEOJSON"), (state_poly, "_STATE.GEOJSON")]:
            p = pick(suffix)
            if p is not None:
                target.append(lower(gpd.read_file(p)))

    def cat(frames):
        if not frames:
            return None
        g = gpd.GeoDataFrame(pd.concat(frames, ignore_index=True), crs=frames[0].crs)
        return g.to_crs(CRS)

    sub = cat(sub)
    sub = sub.rename(columns={"sdtcode11": "tehsil", "sdtname": "tehsil_name", "dtcode11": "district",
                              "dtname": "district_name"})
    sub["district"] = sub.district.astype(str).str.strip().map(lambda d: cfg["district_2011"].get(d, d))
    sub = sub[["tehsil", "tehsil_name", "district", "district_name", "geometry"]]
    sub["tehsil"] = sub.tehsil.astype(str).str.strip()
    vil = cat(vil)
    if vil is not None:
        vil = vil.rename(columns={"vilnam_soi": "name", "sdtcode11": "tehsil"})
        keep = ["vilcode11", "name", "geometry"] + (["tehsil"] if "tehsil" in vil else [])
        vil = vil[keep]
        if "tehsil" in vil:
            vil["tehsil"] = vil.tehsil.astype(str).str.strip()
    return sub, vil, cat(cur_ac), cat(cur_pc), cat(state_poly)


def draw(G: nx.Graph, units: gpd.GeoDataFrame, nodes: list, k: int, target: float, tol: float,
         cent: dict, steps: int, rng, log=print):
    """Split `nodes` into k contiguous, population-balanced pieces. Returns {uid: 0..k-1}."""
    H = G.subgraph(nodes).copy()
    for n in H.nodes:
        H.nodes[n]["pop"] = float(units.at[n, "pop"])
        H.nodes[n]["tehsil"] = units.at[n, "tehsil"]
    if k == 1:
        return {n: 0 for n in nodes}, tol
    # Pieces that really are separate (islands, enclaves such as Karaikal or Mahe) cannot be balanced
    # across an artificial bridge. Components are found on real shared borders only.
    real = nx.Graph()
    real.add_nodes_from(H.nodes)
    real.add_edges_from((u, v) for u, v, d in H.edges(data=True) if not d.get("artificial"))
    comps = [set(c) for c in nx.connected_components(real)]
    while len(comps) > 1:  # fold slivers into their nearest piece
        cp = [sum(H.nodes[n]["pop"] for n in c) for c in comps]
        i = min(range(len(comps)), key=lambda j: cp[j])
        if cp[i] >= FOLD_NEAR * target:
            break
        rest = [n for j, c in enumerate(comps) if j != i for n in c]
        a, b = min(((a, b) for a in comps[i] for b in rest),
                   key=lambda q: (cent[q[0]][0] - cent[q[1]][0]) ** 2 + (cent[q[0]][1] - cent[q[1]][1]) ** 2)
        gap = ((cent[a][0] - cent[b][0]) ** 2 + (cent[a][1] - cent[b][1]) ** 2) ** 0.5
        if cp[i] >= 0.5 * target and gap > NEAR_M:
            break  # a genuinely separate piece (island, far enclave): keep it on its own
        real.add_edge(a, b)
        H.add_edge(a, b)
        comps = [set(c) for c in nx.connected_components(real)]
    if len(comps) > 1:
        cp = [sum(H.nodes[n]["pop"] for n in c) for c in comps]
        if k >= len(comps):
            # each piece gets its own seats by population and is drawn on its own
            ks = apportion_seats(pd.Series(cp), k)
            out, used_max, off = {}, tol, 0
            for c, ki, pi in zip(comps, ks, cp):
                part, u = draw(G, units, list(c), int(ki), pi / ki, tol, cent, steps, rng, log)
                out.update({n: off + a for n, a in part.items()})
                used_max, off = max(used_max, u), off + int(ki)
            log(f"    drew {len(comps)} separate pieces with {list(map(int, ks))} seats")
            return out, used_max
        # more pieces than seats: whole pieces are packed into seats by population
        # (a seat then spans water or another state's land, which is unavoidable here)
        loads, out = [0.0] * k, {}
        for j in sorted(range(len(comps)), key=lambda j: -cp[j]):
            g_i = loads.index(min(loads))
            loads[g_i] += cp[j]
            out.update({n: g_i for n in comps[j]})
        worst = max(abs(x / target - 1) for x in loads)
        log(f"    {len(comps)} separate pieces packed into {k} seats, worst {worst:.1%} off")
        return out, max(tol, worst)
    H = connect(H, cent)
    g = Graph.from_networkx(H)
    used, seed_plan = tol, None
    for t in [tol, 0.03, 0.05, 0.08, 0.12, 0.20, 0.30]:
        if t < tol:
            continue
        for attempt in range(SEED_ATTEMPTS):  # one random spanning tree may have no balanced cut
            try:
                seed_plan = recursive_tree_part(g, range(k), target, "pop", t * 0.8, node_repeats=3, rng=rng)
                used = t
                break
            except RuntimeError:
                continue
        if seed_plan is not None:
            break
        log(f"    no seed plan at +/-{t:.1%} after {SEED_ATTEMPTS} trees, relaxing")
    if seed_plan is None:
        raise RuntimeError(f"no seed plan for k={k} on {len(nodes)} units")
    part = Partition(g, seed_plan, {"pop": Tally("pop", alias="pop"), "cut_edges": cut_edges})

    def score(p):
        pg = p.graph
        pairs = {(pg.node_data(n)["tehsil"], p.assignment[n]) for n in pg.node_indices}
        splits = len(pairs) - len({t for t, _ in pairs})
        return len(p["cut_edges"]) + TEHSIL_W * splits

    def within(p):
        return all(abs(v / target - 1) <= used for v in p["pop"].values())

    prop = lambda p: recom(p, "pop", target, used, node_repeats=3, rng=rng)
    best = best_of_chain(part, prop, [contiguous, within], score, steps, beta=0.05, seed=SEED, rng=rng)
    return ({best.graph.node_data(n)["__networkx_node__"]: int(best.assignment[n])
             for n in best.graph.node_indices}, used)


def unique_names(names: pd.Series) -> list:
    dup = names.groupby(names).cumcount()
    cnt = names.groupby(names).transform("size")
    return [f"{n} {ROMAN[i]}" if c > 1 and i < len(ROMAN) else (f"{n} {i + 1}" if c > 1 else n)
            for n, i, c in zip(names, dup, cnt)]


def reserve(frame: pd.DataFrame, n_st: int, n_sc: int, by_district: bool) -> pd.Series:
    """ST seats first, then SC seats, by highest share (Act s.9(1)(c),(d)). A seat gets one or neither."""
    out = pd.Series("GEN", index=frame.index)
    for kind, n, pct, pop in [("ST", n_st, "st_pct", "st_pop"), ("SC", n_sc, "sc_pct", "sc_pop")]:
        if n <= 0:
            continue
        free = frame[out == "GEN"]
        if by_district and frame.district_name.nunique() > 1 and frame[pop].sum() > 0:
            quota = largest_remainder(frame.groupby("district_name")[pop].sum(), n)
            picked = []
            for d, m in quota.items():
                if m > 0:
                    picked += list(free[free.district_name == d].sort_values([pct, "pop"], ascending=False)
                                   .head(int(m)).index)
            # any seats the per-district quota could not place (district already fully reserved)
            left = n - len(picked)
            if left > 0:
                picked += list(free.drop(index=picked, errors="ignore")
                               .sort_values([pct, "pop"], ascending=False).head(left).index)
        else:
            picked = list(free.sort_values([pct, "pop"], ascending=False).head(n).index)
        out.loc[picked] = kind
    return out


def run(code: str, shp: Path, log=print) -> dict:
    t0 = time.time()
    cfg = config(code)
    rng = random.Random(SEED)
    out_dir = ROOT / "outputs" / "states" / code
    out_dir.mkdir(parents=True, exist_ok=True)
    log(f"[{code}] {cfg['name']}: AC {cfg['current_ac']} PC {cfg['current_pc']}")

    sub, vil, cur_ac, cur_pc, state_poly = read_layers(shp, cfg, log)
    districts = set(sub.district)
    pca = census.load(cfg["census_states"], districts)
    log(f"  {len(sub)} tehsils, {0 if vil is None else len(vil)} villages, "
        f"{pca['files']} PCA workbooks, census pop {int(pca['district'].TOT_P.sum()):,}")

    n_pc = uplift(cfg["current_pc"])
    n_ac = uplift(cfg["current_ac"]) if cfg["current_ac"] else 0
    seats_for_cap = n_ac or n_pc
    cap = max(1500.0, pca["district"].TOT_P.sum() / seats_for_cap / UNITS_PER_SEAT)
    max_units = max(3000, seats_for_cap * UNITS_PER_SEAT)
    units, G, quality = build_units(sub, vil, pca, cap, max_units=max_units, log=log)
    units = units.set_index("uid", drop=False)
    cent = {u: (g.x, g.y) for u, g in units.representative_point().items()}
    P = units["pop"].sum()
    ideal_ac = P / n_ac if n_ac else None
    ideal_pc = P / n_pc

    tols = {}
    if n_ac:
        # ---- Stage 2: ACs per district --------------------------------------
        # A district whose best whole-seat average is further than DISTRICT_BAND from the state average
        # (or that is too small for one average seat) is paired with its smallest neighbour and the
        # seats re-apportioned. The 2008 Commission kept
        # ACs inside districts "as far as practicable"; this is the practicable exception.
        units["dgroup"] = units.district
        groups = {d: [d] for d in units.district.unique()}
        dadj = nx.Graph()
        dadj.add_nodes_from(groups)
        for u, v in G.edges:
            a, b = units.at[u, "district"], units.at[v, "district"]
            if a != b:
                dadj.add_edge(a, b)

        def apportion():
            gpop = units.groupby("dgroup")["pop"].sum()
            k = largest_remainder(gpop, n_ac, minimum=1)
            while True:  # move single seats while that lowers the worst group-average deviation
                best_k = k
                for a in k.index:
                    for b in k.index:
                        if a == b or k[b] <= 1:
                            continue
                        t = k.copy()
                        t[a] += 1
                        t[b] -= 1
                        if (gpop / t / ideal_ac - 1).abs().max() < (gpop / best_k / ideal_ac - 1).abs().max() - 1e-9:
                            best_k = t
                if best_k is k:
                    return gpop, k
                k = best_k

        while len(groups) > 1:
            gpop, k_try = apportion()
            dev = (gpop / k_try / ideal_ac - 1).abs()
            if dev.max() <= DISTRICT_BAND and gpop.min() >= MERGE_SHARE * ideal_ac:
                break
            a = dev.idxmax() if dev.max() > DISTRICT_BAND else gpop.idxmin()
            nbrs = [n for n in dadj.neighbors(a) if n != a]
            if not nbrs:
                break
            b = min(nbrs, key=lambda n: gpop[n])
            log(f"  district group {a} ({int(gpop[a]):,} people, {dev[a]:.1%} off the average at {int(k_try[a])} seats) paired with {b}")
            units.loc[units.dgroup == a, "dgroup"] = b
            groups[b] += groups.pop(a)
            dadj = nx.contracted_nodes(dadj, b, a, self_loops=False)
        merged = {b: v for b, v in groups.items() if len(v) > 1}

        dpop, k_d = apportion()
        assert k_d.sum() == n_ac, (k_d.sum(), n_ac)

        # ---- Stage 3: ACs inside each district --------------------------------
        assign, ac_id = {}, 0
        for d, k in k_d.items():
            nodes = units.index[units.dgroup == d].tolist()
            part, used = draw(G, units, nodes, int(k), dpop[d] / k, AC_TOL, cent, AC_STEPS, rng, log)
            tols[d] = used
            for u, a in part.items():
                assign[u] = ac_id + a
            ac_id += int(k)
            log(f"  district {d}: {int(k)} ACs from {len(nodes)} units (+/-{used:.1%})")
        units["ac_tmp"] = units.uid.map(assign)
    else:
        merged = {}
        # No legislative assembly: draw Lok Sabha seats straight from the units.
        part, used = draw(G, units, list(units.index), n_pc, ideal_pc, PC_TOL, cent, PC_STEPS, rng, log)
        units["ac_tmp"] = units.uid.map(part)
        tols["state"] = used
        k_d = pd.Series(dtype=int)

    # ---- Stage 4: PCs = contiguous groups of whole ACs ----------------------
    acpop = units.groupby("ac_tmp")["pop"].sum()
    if not n_ac:
        pc_of_ac = {int(a): int(a) for a in acpop.index}
    elif n_pc == 1:
        pc_of_ac = {int(a): 0 for a in acpop.index}
    else:
        A = nx.Graph()
        acdist = units.groupby("ac_tmp").dgroup.first()
        for a in acpop.index:
            A.add_node(int(a), pop=float(acpop[a]), count=1, district=acdist[a])
        for u, v in G.edges:
            a, b = assign[u], assign[v]
            if a != b:
                A.add_edge(a, b)
        A = connect(A, {int(a): (units[units.ac_tmp == a].geometry.union_all().centroid.x,
                                 units[units.ac_tmp == a].geometry.union_all().centroid.y)
                        for a in acpop.index})
        ga = Graph.from_networkx(A)
        seed_pc = None
        for tol in [PC_TOL, 0.07, 0.10, 0.15, 0.20]:
            for attempt in range(8):  # a random spanning tree sometimes has no balanced cut
                try:
                    seed_pc = recursive_tree_part(ga, range(n_pc), ideal_pc, "pop", tol * 0.8,
                                                  node_repeats=5, rng=rng)
                    break
                except RuntimeError:
                    continue
            if seed_pc is not None:
                break
        if seed_pc is None:
            raise RuntimeError("no PC seed plan found")
        part = Partition(ga, seed_pc, {"pop": Tally("pop", alias="pop"),
                                       "count": Tally("count", alias="count"), "cut_edges": cut_edges})

        def pc_score(p):
            dev = sum(abs(v / ideal_pc - 1) for v in p["pop"].values())
            pg = p.graph
            pairs = {(pg.node_data(n)["district"], p.assignment[n]) for n in pg.node_indices}
            d_splits = len(pairs) - len({d for d, _ in pairs})
            return 100 * dev + 2 * len(p["cut_edges"]) + DIST_W * d_splits

        # The seed may be loose, but every ReCom step re-cuts a pair to within PC_TOL, so the chain
        # pulls the plan back inside the band as it runs.
        prop = lambda p: recom(p, "pop", ideal_pc, PC_TOL, node_repeats=5, rng=rng)
        best = best_of_chain(part, prop, [contiguous], pc_score, max(PC_STEPS, 150 * n_pc),
                             beta=0.1, seed=SEED, rng=rng)
        pc_of_ac = {int(best.graph.node_data(n)["__networkx_node__"]): int(best.assignment[n])
                    for n in best.graph.node_indices}
        log(f"  PC score {pc_score(part):.1f} -> {pc_score(best):.1f} (+/-{tol:.0%})")

    # ---- Geometry, numbering and names --------------------------------------
    units["pc_tmp"] = units.ac_tmp.map(pc_of_ac)
    ac = units.dissolve("ac_tmp", aggfunc={"pop": "sum", "sc_pop": "sum", "st_pop": "sum",
                                           "district_name": "first", "pc_tmp": "first"})
    ac["geometry"] = ac.buffer(30).buffer(-30).apply(fill_holes)
    main_t = units.groupby(["ac_tmp", "tehsil_name"])["pop"].sum().reset_index() \
        .sort_values("pop").groupby("ac_tmp").tail(1).set_index("ac_tmp").tehsil_name
    ac["name"] = main_t
    ac["name"] = unique_names(ac["name"].fillna("Unnamed").astype(str).str.title())

    pc = ac.dissolve("pc_tmp", aggfunc={"pop": "sum", "sc_pop": "sum", "st_pop": "sum"})
    pc["geometry"] = pc.geometry.apply(fill_holes)
    pc["y"] = pc.representative_point().y
    pc["pc_no"] = pc.y.rank(ascending=False, method="first").astype(int)
    ac["pc_no"] = ac.pc_tmp.map(pc.pc_no)
    ac["y"] = ac.representative_point().y
    ac = ac.sort_values(["pc_no", "y"], ascending=[True, False])
    ac["ac_no"] = range(1, len(ac) + 1)
    pc_name = ac.groupby(["pc_no", "district_name"])["pop"].sum().reset_index() \
        .sort_values("pop").groupby("pc_no").tail(1).set_index("pc_no").district_name
    pc = pc.set_index("pc_no").sort_index()
    pc["name"] = unique_names(pc_name.reindex(pc.index).fillna("Unnamed").astype(str).str.title())
    pc["district_name"] = pc_name.reindex(pc.index)

    # ---- Stage 5: reservation ------------------------------------------------
    sc_share, st_share = units.sc_pop.sum() / P, units.st_pop.sum() / P
    n_sc_ac, n_st_ac = round(n_ac * sc_share), round(n_ac * st_share)
    n_sc_pc, n_st_pc = round(n_pc * sc_share), round(n_pc * st_share)
    for frame, nst, nsc, per_district in [(ac, n_st_ac, n_sc_ac, True), (pc, n_st_pc, n_sc_pc, False)]:
        frame["sc_pct"] = frame.sc_pop / frame["pop"] * 100
        frame["st_pct"] = frame.st_pop / frame["pop"] * 100
        frame["reserved"] = reserve(frame, nst, nsc, per_district)

    # ---- Metrics -------------------------------------------------------------
    ac["dev_pct"] = (ac["pop"] / (ideal_ac or 1) - 1) * 100
    pc["dev_pct"] = (pc["pop"] / ideal_pc - 1) * 100
    ac["polsby_popper"] = ac.geometry.apply(polsby_popper)
    pc["polsby_popper"] = pc.geometry.apply(polsby_popper)
    units["ac_no"] = units.ac_tmp.map(ac.set_index("ac_tmp").ac_no if "ac_tmp" in ac else ac.ac_no)
    units["pc_no"] = units.ac_no.map(ac.set_index("ac_no").pc_no)
    t_split = int((units.groupby("tehsil").ac_no.nunique() > 1).sum())
    tshare = units.groupby(["ac_no", "tehsil"])["pop"].sum().groupby(level=0).max() / \
        units.groupby("ac_no")["pop"].sum()
    d_split_pc = int((units.groupby("district").pc_no.nunique() > 1).sum())
    units["dgroup"] = units.get("dgroup", units.district)

    m = {
        "label": NOTE.upper(), "state": cfg["name"], "code": code, "seed": SEED,
        "population_2011": int(round(P)), "population_2011_states_json": cfg["population2011"],
        "data": quality,
        "assembly": None if not n_ac else {
            "current": cfg["current_ac"], "simulated": n_ac, "ideal_pop": round(ideal_ac),
            "max_dev_pct": round(float(ac.dev_pct.abs().max()), 2),
            "mean_abs_dev_pct": round(float(ac.dev_pct.abs().mean()), 2),
            "mean_polsby_popper": round(float(ac.polsby_popper.mean()), 3),
            "tehsils_split": t_split, "tehsils_total": int(units.tehsil.nunique()),
            "acs_within_one_tehsil": int((tshare > 0.999).sum()),
            "districts_crossed": int(sum(len(v) for v in merged.values()) - len(merged)),
            "district_groups_merged": {str(k): [str(x) for x in v] for k, v in merged.items()},
            "sc_reserved": int((ac.reserved == "SC").sum()), "st_reserved": int((ac.reserved == "ST").sum()),
        },
        "lok_sabha": {
            "current": cfg["current_pc"], "simulated": n_pc, "ideal_pop": round(ideal_pc),
            "max_dev_pct": round(float(pc.dev_pct.abs().max()), 2),
            "mean_polsby_popper": round(float(pc.polsby_popper.mean()), 3),
            "districts_split_across_pcs": d_split_pc,
            "acs_per_pc": None if not n_ac else sorted(ac.groupby("pc_no").size().unique().tolist()),
            "sc_reserved": int((pc.reserved == "SC").sum()), "st_reserved": int((pc.reserved == "ST").sum()),
        },
        "sc_share_pct": round(sc_share * 100, 2), "st_share_pct": round(st_share * 100, 2),
        "relaxed_tolerance": {str(d): t for d, t in tols.items() if t > AC_TOL},
        "acs_per_district": {} if not n_ac else k_d.rename(
            units.groupby("dgroup").district_name.first()).to_dict(),
        "runtime_s": None,
    }
    for layer, cur in [("current_ac", cur_ac), ("current_pc", cur_pc)]:
        if cur is None and layer == "current_pc" and cfg["current_pc"] == 1 and state_poly is not None:
            cur = state_poly.assign(pc_no=1, pc_name=cfg["name"])  # single-seat UT: the whole UT
        if cur is not None:
            cur.to_crs(4326).to_file(out_dir / f"{layer}.geojson", driver="GeoJSON")
            m[f"{layer}_mean_polsby_popper"] = round(float(cur.to_crs(CRS).geometry.apply(polsby_popper).mean()), 3)

    m["runtime_s"] = round(time.time() - t0, 1)
    (out_dir / "metrics.json").write_text(json.dumps(m, indent=2, default=str))
    cols = ["ac_no", "name", "pc_no", "district_name", "reserved", "pop", "dev_pct", "sc_pct", "st_pct",
            "polsby_popper"]
    ac[cols].round(3).to_csv(out_dir / "simulated_ac.csv", index=False)
    pc.reset_index()[["pc_no", "name", "reserved", "pop", "dev_pct", "sc_pct", "st_pct", "polsby_popper"]] \
        .round(3).to_csv(out_dir / "simulated_pc.csv", index=False)
    ac.assign(note=NOTE)[cols + ["note", "geometry"]].to_crs(4326) \
        .to_file(out_dir / "simulated_ac.geojson", driver="GeoJSON")
    pc.reset_index().assign(note=NOTE)[["pc_no", "name", "reserved", "pop", "dev_pct", "sc_pct", "st_pct",
                                        "note", "geometry"]].to_crs(4326) \
        .to_file(out_dir / "simulated_pc.geojson", driver="GeoJSON")
    log(f"[{code}] done in {m['runtime_s']}s: {n_ac or '-'} ACs, {n_pc} PCs, "
        f"AC dev {m['assembly']['max_dev_pct'] if n_ac else '-'}%, PC dev {m['lok_sabha']['max_dev_pct']}%")
    return m


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("codes", nargs="+")
    ap.add_argument("--shp", default="/tmp/claude-0/probe/IS")
    args = ap.parse_args()
    for code in args.codes:
        try:
            run(code, Path(args.shp))
        except Exception:
            traceback.print_exc()
            (ROOT / "outputs" / "states" / code).mkdir(parents=True, exist_ok=True)
            (ROOT / "outputs" / "states" / code / "FAILED.txt").write_text(traceback.format_exc())


if __name__ == "__main__":
    main()
