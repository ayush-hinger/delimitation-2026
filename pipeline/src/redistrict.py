"""Illustrative redistricting of Haryana under a uniform 50% seat increase.

ILLUSTRATIVE SIMULATION - NOT AN OFFICIAL OR PREDICTED DELIMITATION.

Stage 1  Seats:         ACs 90 -> 135, PCs 10 -> 15 (each PC = 9 whole ACs, as today).
Stage 2  ACs/district:  largest-remainder apportionment of 135 ACs on 2011 district pop.
Stage 3  ACs:           inside each district, a random spanning-tree split (GerryChain
                        recursive_tree_part) gives contiguous, population-balanced seeds;
                        a ReCom Markov chain then improves compactness and keeps tehsils
                        whole where it can. ACs never cross 2011 district lines.
Stage 4  PCs:           the 135 ACs are grouped into 15 contiguous blocks of exactly 9,
                        optimised for population balance and compactness.
Stage 5  Reservation:   SC seats = state SC share x seats (Art. 330/332); SC ACs are
                        apportioned to districts by SC population, then picked inside a
                        district by highest SC share. ST share in Haryana is 0.
"""
import json
import math
import random
from collections import Counter, defaultdict
from pathlib import Path

import geopandas as gpd
import networkx as nx
import numpy as np
import pandas as pd
from gerrychain import Graph, MarkovChain, Partition
from gerrychain.constraints import contiguous
from gerrychain.proposals import recom
from gerrychain.tree import recursive_tree_part
from gerrychain.updaters import Tally, cut_edges

ROOT = Path(__file__).resolve().parents[1]
DATA, OUT = ROOT / "data", ROOT / "outputs"
CRS = 32643
SEED = 2026
RNG = random.Random(SEED)  # one shared generator: passing an int re-seeds every call
CUR_AC, CUR_PC, UPLIFT = 90, 10, 1.5
AC_TOL = 0.025       # AC pop within +/-2.5% of its district's average AC (=> within ~±10% of state ideal)
PC_STEPS, AC_STEPS = 8000, 1500
TEHSIL_W = 4.0       # score weight of one extra tehsil split vs one cut edge
DIST_W = 6.0         # PC score weight of one extra district split across PCs


def largest_remainder(weights: pd.Series, seats: int, minimum: int = 0) -> pd.Series:
    q = weights / weights.sum() * seats
    base = np.maximum(np.floor(q).astype(int), minimum)
    left = seats - base.sum()
    order = (q - np.floor(q)).sort_values(ascending=False).index
    for i in order[:left]:
        base[i] += 1
    return base


def connect(G: nx.Graph, cent: dict) -> nx.Graph:
    """Join disconnected pieces of a district graph at their nearest centroids."""
    comps = sorted(nx.connected_components(G), key=len, reverse=True)
    main = set(comps[0])
    for c in comps[1:]:
        a, b = min(((a, b) for a in c for b in main),
                   key=lambda p: (cent[p[0]][0] - cent[p[1]][0]) ** 2 + (cent[p[0]][1] - cent[p[1]][1]) ** 2)
        G.add_edge(a, b)
        main |= c
    return G


def fill_holes(g, max_area=3e6):
    """Drop interior gaps (< 3 km2) left by unmapped slivers between village polygons."""
    from shapely.geometry import MultiPolygon, Polygon
    polys = getattr(g, "geoms", [g])
    out = [Polygon(p.exterior, [r for r in p.interiors if Polygon(r).area > max_area]) for p in polys]
    return out[0] if len(out) == 1 else MultiPolygon(out)


def metropolis(score, beta):
    def accept(p):
        if p.parent is None:
            return True
        d = score(p) - score(p.parent)
        return d <= 0 or random.random() < math.exp(-beta * d)
    return accept


def best_of_chain(part, proposal, constraints, score, steps, beta, seed):
    random.seed(seed)
    chain = MarkovChain(proposal, constraints, metropolis(score, beta), part, steps, rng=RNG)
    best, best_s = part, score(part)
    it = iter(chain)
    while True:
        try:
            p = next(it)
        except StopIteration:
            break
        except RuntimeError:  # ReCom found no balanced cut for a pair: stop, keep best so far
            break
        s = score(p)
        if s < best_s:
            best, best_s = p, s
    return best


def main():
    units = gpd.read_file(DATA / "units.geojson").to_crs(CRS)
    units = units.set_index("uid", drop=False)
    G = nx.node_link_graph(json.load(open(DATA / "units_graph.json")), edges="edges")
    cent = {u: (g.x, g.y) for u, g in units.representative_point().items()}
    P = units["pop"].sum()
    n_ac, n_pc = round(CUR_AC * UPLIFT), round(CUR_PC * UPLIFT)
    ideal_ac, ideal_pc = P / n_ac, P / n_pc

    # ---- Stage 2: ACs per district ------------------------------------------
    dpop = units.groupby("district")["pop"].sum()
    k_d = largest_remainder(dpop, n_ac, minimum=1)
    # Rounding can leave a district's average seat far from the state ideal (e.g. a
    # 5.55 quota rounded to 5 gives +11%). Move single seats between districts while
    # that lowers the worst district-average deviation.
    def worst(k):
        return (dpop / k / ideal_ac - 1).abs().max()

    while True:
        best_k = k_d
        for a in k_d.index:
            for b in k_d.index:
                if a == b or k_d[b] <= 1:
                    continue
                t = k_d.copy()
                t[a] += 1
                t[b] -= 1
                if worst(t) < worst(best_k) - 1e-9:
                    best_k = t
        if best_k is k_d:
            break
        k_d = best_k
    assert k_d.sum() == n_ac

    # ---- Stage 3: ACs inside each district ----------------------------------
    assign = {}
    tols = {}
    ac_id = 0
    for d, k in k_d.items():
        nodes = units.index[units.district == d].tolist()
        H = connect(G.subgraph(nodes).copy(), cent)
        for n in H.nodes:
            H.nodes[n]["pop"] = float(units.at[n, "pop"])
            H.nodes[n]["tehsil"] = units.at[n, "tehsil"]
        g = Graph.from_networkx(H)
        target = dpop[d] / k
        # Dense cities make tight balance hard; relax this district's tolerance stepwise if
        # no balanced seed plan exists (reported in metrics as district_tolerance).
        for tol in [AC_TOL, 0.03, 0.04, 0.05, 0.06]:
            try:
                seed_plan = recursive_tree_part(g, range(k), target, "pop", tol * 0.8,
                                                node_repeats=2, rng=RNG)
                break
            except RuntimeError:
                print(f"district {d}: no seed plan at +/-{tol:.1%}, relaxing")
        else:
            raise
        tols[d] = tol
        part = Partition(g, seed_plan, {"pop": Tally("pop", alias="pop"), "cut_edges": cut_edges})

        def score(p):
            pg = p.graph
            pairs = {(pg.node_data(n)["tehsil"], p.assignment[n]) for n in pg.node_indices}
            splits = len(pairs) - len({t for t, _ in pairs})
            return len(p["cut_edges"]) + TEHSIL_W * splits

        def within(p, target=target, tol=tol):
            return all(abs(v / target - 1) <= tol for v in p["pop"].values())

        prop = lambda p, target=target, tol=tol: recom(p, "pop", target, tol, node_repeats=2, rng=RNG)
        best = best_of_chain(part, prop, [contiguous, within], score, AC_STEPS if k > 1 else 0,
                             beta=0.05, seed=SEED)
        for n in best.graph.node_indices:
            assign[best.graph.node_data(n)["__networkx_node__"]] = ac_id + int(best.assignment[n])
        ac_id += k
        print(f"district {d}: {k} ACs, score {score(part):.0f} -> {score(best):.0f}")

    units["ac_tmp"] = units.uid.map(assign)

    # ---- Stage 4: PCs = 15 contiguous blocks of 9 ACs ------------------------
    acpop = units.groupby("ac_tmp")["pop"].sum()
    A = nx.Graph()
    acdist = units.groupby("ac_tmp").district.first()
    for a in acpop.index:
        A.add_node(int(a), pop=float(acpop[a]), count=1, district=acdist[a])
    for u, v in G.edges:
        a, b = assign[u], assign[v]
        if a != b:
            A.add_edge(a, b)
    ga = Graph.from_networkx(A)
    per = n_ac // n_pc
    for attempt in range(1, 31):  # a random spanning tree sometimes has no 9-AC cut; redraw
        try:
            seed_pc = recursive_tree_part(ga, range(n_pc), per, "count", 0.01, node_repeats=5, rng=RNG)
            break
        except RuntimeError:
            print(f"PC seed attempt {attempt} failed, redrawing")
    else:
        raise RuntimeError("no PC seed plan found")
    part = Partition(ga, seed_pc, {"pop": Tally("pop", alias="pop"), "count": Tally("count", alias="count"),
                                   "cut_edges": cut_edges})

    def pc_score(p):
        dev = sum(abs(v / ideal_pc - 1) for v in p["pop"].values())
        pg = p.graph
        pairs = {(pg.node_data(n)["district"], p.assignment[n]) for n in pg.node_indices}
        d_splits = len(pairs) - len({d for d, _ in pairs})
        return 100 * dev + 2 * len(p["cut_edges"]) + DIST_W * d_splits

    prop = lambda p: recom(p, "count", per, 0.01, node_repeats=5, rng=RNG)
    best = best_of_chain(part, prop, [contiguous], pc_score, PC_STEPS, beta=0.1, seed=SEED)
    assert set(Counter(best["count"].values()).keys()) == {per}
    pc_of_ac = {int(best.graph.node_data(n)["__networkx_node__"]): int(best.assignment[n])
                for n in best.graph.node_indices}
    print(f"PC score {pc_score(part):.1f} -> {pc_score(best):.1f}")

    # ---- Build output geometries and numbering ------------------------------
    units["pc_tmp"] = units.ac_tmp.map(pc_of_ac)
    ac = units.dissolve("ac_tmp", aggfunc={"pop": "sum", "sc_pop": "sum", "st_pop": "sum",
                                           "district_name": "first", "pc_tmp": "first"})
    ac["geometry"] = ac.buffer(30).buffer(-30).apply(fill_holes)  # close digitising slivers
    # name each AC after the tehsil holding most of its people
    main_t = units.groupby(["ac_tmp", "tehsil_name"])["pop"].sum().reset_index() \
        .sort_values("pop").groupby("ac_tmp").tail(1).set_index("ac_tmp").tehsil_name
    ac["name"] = main_t
    dup = ac.groupby("name").cumcount()
    cnt = ac.groupby("name")["name"].transform("size")
    roman = "I II III IV V VI VII VIII IX X XI XII XIII XIV XV XVI XVII XVIII XIX XX".split()
    ac["name"] = [f"{n} {roman[i]}" if c > 1 else n for n, i, c in zip(ac.name, dup, cnt)]

    pc = ac.dissolve("pc_tmp", aggfunc={"pop": "sum", "sc_pop": "sum", "st_pop": "sum"})
    # number PCs north->south, then ACs within PC north->south (like ECI's lists)
    pc["geometry"] = pc.geometry.apply(fill_holes)
    pc["y"] = pc.representative_point().y
    pc["pc_no"] = pc.y.rank(ascending=False, method="first").astype(int)
    ac["pc_no"] = ac.pc_tmp.map(pc.pc_no)
    ac["y"] = ac.representative_point().y
    ac = ac.sort_values(["pc_no", "y"], ascending=[True, False])
    ac["ac_no"] = range(1, len(ac) + 1)
    # name each PC after the district holding most of its people (I/II if repeated)
    pc_name = ac.groupby(["pc_no", "district_name"])["pop"].sum().reset_index() \
        .sort_values("pop").groupby("pc_no").tail(1).set_index("pc_no").district_name
    pc = pc.set_index("pc_no").sort_index()
    pc["name"] = pc_name
    dup, cnt = pc.groupby("name").cumcount(), pc.groupby("name")["name"].transform("size")
    pc["name"] = [f"{n} {roman[i]}" if c > 1 else n for n, i, c in zip(pc.name, dup, cnt)]

    # ---- Stage 5: SC reservation --------------------------------------------
    sc_share = units.sc_pop.sum() / P
    st_share = units.st_pop.sum() / P
    n_sc_ac, n_st_ac = round(n_ac * sc_share), round(n_ac * st_share)
    n_sc_pc, n_st_pc = round(n_pc * sc_share), round(n_pc * st_share)
    ac["sc_pct"] = ac.sc_pop / ac["pop"] * 100
    dsc = units.groupby("district_name").sc_pop.sum()
    sc_by_d = largest_remainder(dsc, n_sc_ac)
    ac["reserved"] = "GEN"
    for d, m in sc_by_d.items():
        pick = ac[ac.district_name == d].sort_values(["sc_pct", "pop"], ascending=False).head(m)
        ac.loc[pick.index, "reserved"] = "SC"
    pc["sc_pct"] = pc.sc_pop / pc["pop"] * 100
    pc["reserved"] = "GEN"
    pc.loc[pc.sc_pct.nlargest(n_sc_pc).index, "reserved"] = "SC"

    # ---- Metrics ---------------------------------------------------------------
    def pp(g):
        return 4 * math.pi * g.area / g.length ** 2

    ac["dev_pct"] = (ac["pop"] / ideal_ac - 1) * 100
    pc["dev_pct"] = (pc["pop"] / ideal_pc - 1) * 100
    ac["polsby_popper"] = ac.geometry.apply(pp)
    pc["polsby_popper"] = pc.geometry.apply(pp)
    units["ac_no"] = units.ac_tmp.map(ac.ac_no)
    units["pc_no"] = units.ac_no.map(ac.set_index("ac_no").pc_no)
    t_split = (units.groupby("tehsil").ac_no.nunique() > 1).sum()
    # share of each AC's people that live in its single largest tehsil
    tshare = units.groupby(["ac_no", "tehsil"])["pop"].sum().groupby(level=0).max() / \
        units.groupby("ac_no")["pop"].sum()
    d_split_pc = (units.groupby("district").pc_no.nunique() > 1).sum()
    cur_ac = gpd.read_file(DATA / "current_ac.geojson").to_crs(CRS)
    cur_pc = gpd.read_file(DATA / "current_pc.geojson").to_crs(CRS)
    m = {
        "label": "ILLUSTRATIVE SIMULATION - not an official or predicted delimitation",
        "state": "Haryana", "population_2011": int(P), "seed": SEED,
        "assembly": {"current": CUR_AC, "simulated": n_ac, "ideal_pop": round(ideal_ac),
                     "max_dev_pct": round(ac.dev_pct.abs().max(), 2),
                     "mean_abs_dev_pct": round(ac.dev_pct.abs().mean(), 2),
                     "mean_polsby_popper": round(ac.polsby_popper.mean(), 3),
                     "current_mean_polsby_popper": round(cur_ac.geometry.apply(pp).mean(), 3),
                     "tehsils_split": int(t_split), "tehsils_total": int(units.tehsil.nunique()),
                     "acs_within_one_tehsil": int((tshare > 0.999).sum()),
                     "mean_share_in_main_tehsil": round(float(tshare.mean()), 3),
                     "districts_crossed": 0, "sc_reserved": int(n_sc_ac), "st_reserved": int(n_st_ac),
                     "current_sc_reserved": 17},
        "lok_sabha": {"current": CUR_PC, "simulated": n_pc, "acs_per_pc": per, "ideal_pop": round(ideal_pc),
                      "max_dev_pct": round(pc.dev_pct.abs().max(), 2),
                      "mean_polsby_popper": round(pc.polsby_popper.mean(), 3),
                      "current_mean_polsby_popper": round(cur_pc.geometry.apply(pp).mean(), 3),
                      "districts_split_across_pcs": int(d_split_pc),
                      "sc_reserved": int(n_sc_pc), "st_reserved": int(n_st_pc), "current_sc_reserved": 2},
        "relaxed_district_tolerance": {str(d): t for d, t in tols.items() if t > AC_TOL},
        "sc_share_pct": round(sc_share * 100, 2), "acs_per_district": k_d.rename(
            units.groupby("district").district_name.first()).to_dict(),
    }
    OUT.mkdir(exist_ok=True)
    json.dump(m, open(OUT / "metrics.json", "w"), indent=2)
    cols = ["ac_no", "name", "pc_no", "district_name", "reserved", "pop", "dev_pct", "sc_pct", "polsby_popper"]
    ac[cols].round(3).to_csv(OUT / "simulated_ac.csv", index=False)
    pc.reset_index()[["pc_no", "name", "reserved", "pop", "dev_pct", "sc_pct", "polsby_popper"]] \
        .round(3).to_csv(OUT / "simulated_pc.csv", index=False)
    note = "ILLUSTRATIVE SIMULATION - not official"
    ac.assign(note=note)[cols + ["note", "geometry"]].to_crs(4326).to_file(OUT / "simulated_ac.geojson")
    pc.reset_index().assign(note=note)[["pc_no", "name", "reserved", "pop", "dev_pct", "sc_pct", "note", "geometry"]] \
        .to_crs(4326).to_file(OUT / "simulated_pc.geojson")
    units[["uid", "vilcode11", "name", "tehsil_name", "district_name", "pop", "ac_no", "pc_no"]] \
        .to_csv(OUT / "unit_assignment.csv", index=False)
    print(json.dumps(m, indent=2))


if __name__ == "__main__":
    main()
