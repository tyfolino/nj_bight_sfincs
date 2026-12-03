"""AGU poster: what the model computes (Model 2.0.1, the nj2 mesh). -> fig_model.{png,pdf}

    python reports/agu_2026-12/fig_model.py        (plotting only; after maps/prep_model.py)

(a) the whole domain: the mesh by cell size, the forced sea boundary, river inflows, levees / dikes / dams, gauges.
(b) New York Harbor: the Hudson (to 40.86 N), the Upper Bay and the East River (to Hell Gate) are COMPUTED in 2.0;
    the two short forced cuts replace 1.x's boundary at the Narrows and the Kill van Kull.
Inputs: maps/model_*.{npz,csv} (prep_model.py), data/nj2_design/{waterlevel_line,cut_hudson,cut_hell_gate}_nj2.csv,
the Census 1:500k state outlines. Drawn at print size (~20 in wide).
"""

import sys
from pathlib import Path

import geopandas as gpd
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib import patheffects as pe
from matplotlib.colors import BoundaryNorm, ListedColormap
from matplotlib.lines import Line2D
from matplotlib.patches import Patch, Rectangle
from pyproj import Transformer

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
MAPS = HERE / "maps"
sys.path.insert(0, str(MAPS))
from agu_style import FS, C, apply, save  # noqa: E402

CENSUS = ROOT / "logs/power_exposure_v11_2026-11-09/census/cb_2023_us_state_500k.zip"
NJ2 = ROOT / "data/nj2_design"
RES = [25, 50, 100, 200]
RES_COL = [
    "#253494",
    "#2C7FB8",
    "#41B6C4",
    "#C7E9B4",
]  # ColorBrewer YlGnBu (Brewer, Apache-2.0), finest darkest; user 12-01
LEVEE = "#F0E442"  # Okabe-Ito yellow, black-edged: visible on the dark 25 m cells
OLD = "#A6A6A6"  # (light grey: the boundary is black now) Model 1.x's forced arms (Narrows, Kill van Kull), computed since 2.0
SHOW_RING = (
    False  # the region ring (a build input); the coloured mesh already shows the domain
)


def lonlat(path):
    d = pd.read_csv(path, comment="#")
    return Transformer.from_crs(4326, 32618, always_xy=True).transform(
        d.lon.values, d.lat.values
    )


def label(ax, x, y, t, size=FS - 2, **kw):
    ax.text(
        x,
        y,
        t,
        fontsize=size,
        style="italic",
        color="0.15",
        zorder=12,
        path_effects=[pe.withStroke(linewidth=4, foreground="white")],
        **kw,
    )


def draw(ax, grid, ext, z, inflow, gauges, weirs, line, cuts, states, big):
    ax.set_facecolor("#EEF1F4")
    states.plot(ax=ax, color=C["land"], edgecolor="0.55", lw=0.8, zorder=1)
    cmap = ListedColormap(RES_COL)
    norm = BoundaryNorm([0, 37.5, 75, 150, 300], cmap.N)
    ax.imshow(
        np.ma.masked_invalid(grid),
        origin="lower",
        extent=ext,
        cmap=cmap,
        norm=norm,
        interpolation="nearest",
        zorder=2,
    )
    # black boundary with a white casing: legible on the dark 25 m cells and on the sea
    halo = [pe.Stroke(linewidth=5 * big + 3, foreground="white"), pe.Normal()]
    ax.plot(
        *line,
        color=C["boundary"],
        lw=5 * big,
        zorder=6,
        solid_capstyle="round",
        path_effects=halo,
    )
    for cx, cy in cuts:
        ax.plot(
            cx,
            cy,
            color=C["boundary"],
            lw=7 * big,
            zorder=6,
            solid_capstyle="butt",
            path_effects=[
                pe.Stroke(linewidth=7 * big + 3, foreground="white"),
                pe.Normal(),
            ],
        )
    ax.scatter(
        z["forced_x"], z["forced_y"], s=3 * big, color=C["boundary"], lw=0, zorder=6
    )
    for _, w in weirs.groupby("line"):
        ax.plot(
            w.x,
            w.y,
            color=LEVEE,
            lw=3.0 * big,
            zorder=7,
            solid_capstyle="round",
            path_effects=[
                pe.Stroke(linewidth=3.0 * big + 2.4, foreground="black"),
                pe.Normal(),
            ],
        )
    ax.scatter(
        gauges.x,
        gauges.y,
        s=130 * big,
        marker="s",
        facecolor="white",
        edgecolor="black",
        lw=1.8,
        zorder=8,
    )
    ax.scatter(
        inflow.x,
        inflow.y,
        s=230 * big,
        marker="v",
        facecolor=C["accent"],
        edgecolor="black",
        lw=1.0,
        zorder=9,
    )
    ax.set_aspect("equal")
    ax.set_xticks([])
    ax.set_yticks([])
    ax.minorticks_off()


def scalebar(ax, x, y, km, fs):
    ax.plot(
        [x, x + km * 1e3], [y, y], color="black", lw=5, solid_capstyle="butt", zorder=12
    )
    ax.text(
        x + km * 500,
        y + 0.012 * (ax.get_ylim()[1] - ax.get_ylim()[0]),
        f"{km} km",
        ha="center",
        va="bottom",
        fontsize=fs,
        zorder=12,
    )


def main():
    apply()
    z = np.load(MAPS / "model_mesh.npz")
    ext, zext = tuple(z["ext"]), tuple(z["zext"])
    inflow = pd.read_csv(MAPS / "model_inflows.csv")
    gauges = pd.read_csv(MAPS / "model_gauges.csv")
    gauges = gauges[gauges.has_obs]
    weirs = pd.read_csv(MAPS / "model_weirs.csv")
    line = lonlat(NJ2 / "waterlevel_line_nj2.csv")
    cuts = [lonlat(NJ2 / f"cut_{k}_nj2.csv") for k in ("hudson", "hell_gate")]
    states = gpd.read_file(f"zip://{CENSUS}").to_crs(32618)
    states = states[states.STUSPS.isin(["NJ", "NY", "PA", "DE", "MD", "CT"])]
    print(
        f"active {int(z['n_active'])}; by size {dict(zip(z['lev_res'].tolist(), z['lev_n'].tolist()))}; "
        f"inflows {len(inflow)}; gauges drawn {len(gauges)}; weir lines {weirs.line.nunique()}"
    )

    # map extent: the domain, trimmed of the empty ocean margin. Poster slot: 12.8 in wide, aspect ~1.21 (P3).
    E = (ext[0] + 1e3, ext[1] + 6e3, ext[2] + 1e3, ext[3] - 1e3)
    W, H = 12.8, 12.8 / 1.21
    mw = H * (E[1] - E[0]) / (E[3] - E[2])
    gap = 0.2
    zw = W - mw - gap
    zh = zw * (zext[3] - zext[2]) / (zext[1] - zext[0])
    fig = plt.figure(figsize=(W, H))
    ax = fig.add_axes([0, 0, mw / W, 1])
    draw(ax, z["g100"], ext, z, inflow, gauges, weirs, line, cuts, states, 0.55)
    ax.set_xlim(E[0], E[1])
    ax.set_ylim(E[2], E[3])
    if SHOW_RING:
        rx, ry = lonlat(NJ2 / "region_nj2_vertices.csv")
        ax.plot(
            np.r_[rx, rx[:1]],
            np.r_[ry, ry[:1]],
            color="0.35",
            lw=1.2,
            ls="--",
            zorder=5,
        )
    ax.add_patch(
        Rectangle(
            (zext[0], zext[2]),
            zext[1] - zext[0],
            zext[3] - zext[2],
            fill=False,
            edgecolor="black",
            lw=2.0,
            zorder=11,
        )
    )
    ax.text(
        zext[0] - 1500,
        zext[3] - 500,
        "b",
        ha="right",
        va="top",
        fontsize=FS + 2,
        weight="bold",
        zorder=12,
    )
    ax.text(
        0.97,
        0.015,
        "a",
        transform=ax.transAxes,
        ha="right",
        va="bottom",
        fontsize=FS + 4,
        weight="bold",
        zorder=12,
    )
    to = Transformer.from_crs(4326, 32618, always_xy=True).transform
    for t, lo, la, ha in [
        ("Delaware\nBay", -75.17, 39.12, "center"),
        ("Atlantic\nOcean", -74.22, 39.08, "center"),
    ]:
        x, y = to(lo, la)
        if t.endswith("Ocean") or t.endswith("Bay"):
            ax.text(
                x,
                y,
                t,
                fontsize=FS,
                style="italic",
                color="#3A5F7A",
                ha=ha,
                va="center",
                zorder=3,
                path_effects=[pe.withStroke(linewidth=4, foreground="white")],
            )
        else:
            label(ax, x, y, t, size=FS, ha=ha, va="center")
    for name, lo, la in [
        ("NJ", -74.62, 40.10),
        ("PA", -75.45, 40.10),
        ("DE", -75.66, 39.22),
    ]:
        x, y = to(lo, la)
        ax.text(
            x, y, name, fontsize=FS, color="0.5", ha="center", style="italic", zorder=3
        )
    scalebar(ax, E[0] + 6e3, E[2] + 6e3, 25, FS)
    h1 = [Patch(color=c, label=f"{r} m") for r, c in zip(RES, RES_COL)]
    ax.legend(
        handles=h1,
        title="Cell size",
        loc="upper left",
        fontsize=FS,
        title_fontsize=FS,
        frameon=False,
        handlelength=1.0,
        handletextpad=0.4,
        borderaxespad=0.3,
        labelspacing=0.25,
        alignment="left",
    )

    # (b) New York Harbor zoom: 25 m picture of the mesh
    az = fig.add_axes([(mw + gap) / W, (H - zh) / H, zw / W, zh / H])
    draw(az, z["g25"], zext, z, inflow, gauges, weirs, line, cuts, states, 0.9)
    az.set_xlim(zext[0], zext[1])
    az.set_ylim(zext[2], zext[3])
    for s in az.spines.values():
        s.set_linewidth(2.0)
    az.text(
        0.03,
        0.985,
        "b  New York Harbor",
        transform=az.transAxes,
        ha="left",
        va="top",
        fontsize=FS,
        weight="bold",
        zorder=12,
        path_effects=[pe.withStroke(linewidth=5, foreground="white")],
    )
    for t, lo, la, ha, rot in [
        ("Hudson", -74.004, 40.805, "center", 62),
        ("Upper\nBay", -74.045, 40.665, "center", 0),
        ("East R.", -73.962, 40.722, "left", 0),
        ("Newark\nBay", -74.135, 40.675, "center", 0),
    ]:
        x, y = to(lo, la)
        label(az, x, y, t, size=FS, ha=ha, va="center", rotation=rot)
    # (12-01, user: no model versions on the poster) the pre-2.0 forced arms are not drawn
    scalebar(az, zext[0] + 1.5e3, zext[2] + 2e3, 5, FS)

    # symbol legend under the zoom
    al = fig.add_axes([(mw + gap) / W, 0, zw / W, (H - zh - 0.15) / H])
    al.axis("off")
    h2 = [
        Line2D(
            [],
            [],
            color=C["boundary"],
            lw=5,
            label="Open boundary (storm tide)",  # 12-02: the text's term
            path_effects=[pe.Stroke(linewidth=8, foreground="white"), pe.Normal()],
        ),
        Line2D(
            [],
            [],
            color=LEVEE,
            lw=4,
            label="Levees, dikes, dams",
            path_effects=[pe.Stroke(linewidth=6.5, foreground="black"), pe.Normal()],
        ),
        Line2D(
            [],
            [],
            color=C["accent"],
            marker="v",
            ls="",
            ms=15,
            mec="black",
            mew=1.0,
            label=f"River inflows ({len(inflow)})",
        ),
        Line2D(
            [],
            [],
            marker="s",
            ls="",
            ms=12,
            mfc="white",
            mec="black",
            mew=1.6,
            label="Tide gauges",  # no count: 50 drawn, 47 scored (the text's n)
        ),
    ]
    al.legend(
        handles=h2,
        loc="upper left",
        fontsize=FS,
        frameon=False,
        handlelength=1.3,
        handletextpad=0.5,
        borderaxespad=0.0,
        labelspacing=0.12,  # Source Sans runs taller than the old serif
        borderpad=0.0,
    )
    save(fig, "fig_model")


if __name__ == "__main__":
    main()
