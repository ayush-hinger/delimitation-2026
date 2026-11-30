"""Shared helpers for the redistricting pipeline."""
import math
import random

import networkx as nx
import numpy as np
import pandas as pd
from gerrychain import MarkovChain
from shapely.geometry import MultiPolygon, Polygon

# One metre-based projection for the whole country, so every state is measured the same way.
CRS = 7755  # WGS 84 / India NSF LCC


def largest_remainder(weights: pd.Series, seats: int, minimum: int = 0) -> pd.Series:
    q = weights / weights.sum() * seats
    base = np.maximum(np.floor(q).astype(int), minimum)
    left = seats - base.sum()
    order = (q - np.floor(q)).sort_values(ascending=False).index
    i = 0
    while left > 0:
        base[order[i % len(order)]] += 1
        left -= 1
        i += 1
    while left < 0:  # minimum=1 can overshoot in tiny states
        drop = base[base > minimum].index
        if len(drop) == 0:
            break
        base[drop[-1]] -= 1
        left += 1
    return base


def connect(G: nx.Graph, cent: dict) -> nx.Graph:
    """Join disconnected pieces of a graph at their nearest centroids."""
    comps = sorted(nx.connected_components(G), key=len, reverse=True)
    main = set(comps[0])
    for c in comps[1:]:
        a, b = min(((a, b) for a in c for b in main),
                   key=lambda p: (cent[p[0]][0] - cent[p[1]][0]) ** 2 + (cent[p[0]][1] - cent[p[1]][1]) ** 2)
        G.add_edge(a, b)
        main |= c
    return G


def fill_holes(g, max_area=3e6):
    """Drop interior gaps (< 3 km2) left by unmapped slivers between polygons."""
    polys = [p for p in getattr(g, "geoms", [g]) if p.geom_type == "Polygon"]
    if not polys:
        return g
    out = [Polygon(p.exterior, [r for r in p.interiors if Polygon(r).area > max_area]) for p in polys]
    return out[0] if len(out) == 1 else MultiPolygon(out)


def metropolis(score, beta):
    def accept(p):
        if p.parent is None:
            return True
        d = score(p) - score(p.parent)
        return d <= 0 or random.random() < math.exp(-beta * d)
    return accept


def best_of_chain(part, proposal, constraints, score, steps, beta, seed, rng):
    random.seed(seed)
    chain = MarkovChain(proposal, constraints, metropolis(score, beta), part, steps, rng=rng)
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


def polsby_popper(g):
    return 4 * math.pi * g.area / g.length ** 2 if g.length else 0.0
