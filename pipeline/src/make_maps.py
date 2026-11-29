"""Side-by-side maps: current vs simulated Assembly and Lok Sabha constituencies."""
import json
from pathlib import Path

import geopandas as gpd
import matplotlib.pyplot as plt
import networkx as nx
from matplotlib.colors import to_rgb
from matplotlib.patches import Patch

ROOT = Path(__file__).resolve().parents[1]
DATA, OUT = ROOT / "data", ROOT / "outputs"
CRS = 32643
INK, INK2, EDGE = "#191919", "#666666", "#ffffff"
SERIES = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#6a4ce2"]
TINTS = [tuple(0.45 * c + 0.55 for c in to_rgb(h)) for h in SERIES]  # soft fills; borders carry shape


def colour(gdf):
    """Greedy map colouring so neighbours never share a fill."""
    g = gdf.reset_index(drop=True)
    G = nx.Graph()
    G.add_nodes_from(g.index)
    for i, j in zip(*g.geometry.buffer(200).sindex.query(g.geometry.buffer(200), predicate="intersects")):
        if i != j:
            G.add_edge(i, j)
    c = nx.coloring.greedy_color(G, strategy="largest_first")
    return [TINTS[c[i] % len(TINTS)] for i in g.index]


def panel(ax, gdf, title, sub, sc_mask=None, labels=None):
    gdf = gdf.reset_index(drop=True)
    gdf.plot(ax=ax, color=colour(gdf), edgecolor=EDGE, linewidth=0.6)
    if sc_mask is not None:
        gdf[sc_mask.values].plot(ax=ax, facecolor="none", edgecolor=INK2, hatch="////", linewidth=0)
    gdf.boundary.plot(ax=ax, color=INK, linewidth=0.15, alpha=0.5)
    if labels is not None:
        for (_, r), t in zip(gdf.iterrows(), labels):
            p = r.geometry.representative_point()
            ax.annotate(t, (p.x, p.y), ha="center", va="center", fontsize=6.5, color=INK)
    ax.set_title(title, loc="left", fontsize=12, color=INK, fontweight="bold", pad=18)
    ax.text(0, 1.015, sub, transform=ax.transAxes, fontsize=8.5, color=INK2)
    ax.set_axis_off()


def main():
    cur_ac = gpd.read_file(DATA / "current_ac.geojson").to_crs(CRS)
    cur_pc = gpd.read_file(DATA / "current_pc.geojson").to_crs(CRS)
    ac = gpd.read_file(OUT / "simulated_ac.geojson").to_crs(CRS)
    pc = gpd.read_file(OUT / "simulated_pc.geojson").to_crs(CRS)
    m = json.load(open(OUT / "metrics.json"))
    a, l = m["assembly"], m["lok_sabha"]

    fig, axes = plt.subplots(2, 2, figsize=(13, 14.5), dpi=150)
    fig.patch.set_facecolor("#ffffff")
    panel(axes[0, 0], cur_pc, "Lok Sabha today: 10 seats", "2008 delimitation, 2001 census. Hatched = SC reserved (2)",
          cur_pc.PC_NAME.str.contains(r"\(SC\)"), cur_pc.PC_NAME.str.replace(" (SC)", "").str.title())
    panel(axes[0, 1], pc, "Lok Sabha simulated: 15 seats",
          f"2011 census, 9 ACs each, max deviation ±{l['max_dev_pct']:.1f}%. Hatched = SC reserved ({l['sc_reserved']})",
          pc.reserved == "SC", pc.name)
    panel(axes[1, 0], cur_ac, "Vidhan Sabha today: 90 seats", "Hatched = SC reserved (17)",
          cur_ac.AC_NAME.str.contains(r"\(SC\)"))
    panel(axes[1, 1], ac, "Vidhan Sabha simulated: 135 seats",
          f"Never crosses a district, max deviation ±{a['max_dev_pct']:.1f}%. Hatched = SC reserved ({a['sc_reserved']})",
          ac.reserved == "SC")
    fig.suptitle("Haryana after a uniform 50% seat increase: an illustrative simulation",
                 x=0.04, ha="left", fontsize=17, fontweight="bold", color=INK, y=0.985)
    fig.text(0.04, 0.957, "ILLUSTRATIVE SIMULATION, NOT AN OFFICIAL OR PREDICTED DELIMITATION. "
             "Village populations are modelled from real 2011 tehsil totals (spread by area).",
             fontsize=9.5, color="#c0392b", fontweight="bold")
    fig.legend(handles=[Patch(facecolor="white", edgecolor=INK2, hatch="////", label="Reserved for Scheduled Castes")],
               loc="lower left", bbox_to_anchor=(0.04, 0.01), frameon=False, fontsize=9)
    fig.text(0.96, 0.015, "Data: Census of India 2011 via saketlab/censusindia & pigshell; boundaries: "
             "datta07/INDIAN-SHAPEFILES, DataMeet. Method: GerryChain ReCom.", ha="right", fontsize=7.5, color=INK2)
    plt.subplots_adjust(left=0.03, right=0.97, top=0.92, bottom=0.04, wspace=0.05, hspace=0.12)
    fig.savefig(OUT / "haryana_current_vs_simulated.png", facecolor=fig.get_facecolor())
    print("saved")


if __name__ == "__main__":
    main()
