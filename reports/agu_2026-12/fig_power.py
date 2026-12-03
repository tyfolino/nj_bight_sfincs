"""AGU poster: NJ power plants + substations Sandy floods, 2012 Topography vs Current Topography (Model 2.0.1). -> fig_power.*

    python reports/agu_2026-12/fig_power.py        (plotting only)

(a) Sandy on the 2012 ground, (b) the same storm on today's (2026) ground, (c) Newark Bay / Hudson waterfront zoom of
(b). Rings = the sites whose state differs between (a) and (b) (maps/power_changes.py). Same storm, same 2012 sea level
in both runs; the ground, buildings and today's walls / gates differ (README).
Inputs: reports/poster_2026-11-13/exposure/v201_{2012,2026}bed_{assets.csv,faces.npz} (exposure_poster.py),
the water layer maps/<domain>__<arm>__wet15.tif (maps/run_wet15.py = the 11-13 poster's fig3_wet_layer, unchanged).
Drawn at the poster slot size, 14.0 x 9.5 in (12-01 academic layout), so font sizes are printed sizes.
12-01 (James's review): labels "2012 Topography" / "Current Topography"; no big counts on the maps (the bar chart
in fig_slr carries them); marker SHAPE = kind (square = power plant, circle = substation), colour = state.
"""

import sys
from pathlib import Path

import geopandas as gpd
import matplotlib.pyplot as plt
import pandas as pd
import rasterio
from matplotlib.lines import Line2D
from matplotlib.patches import Patch, Rectangle

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
MAPS = HERE / "maps"
sys.path[:0] = [str(MAPS), str(ROOT / "reports/poster_2026-11-13")]
from agu_style import (  # noqa: E402
    FS,
    C,  # noqa: E402
    apply,
    save,
)
from fig3_power_compact import (
    shade15,  # noqa: E402  (the 11-13 poster's water layer + model edge)
)
from fig4_power import CENSUS, FLOOD, ZOOM, basemap, load  # noqa: E402

SHAPE = {"plant": "s", "substation": "o"}  # 12-01: kind by marker shape
LEG_FS = FS - 4  # legend text (24 pt printed)
# 12-02 (Fable print check): markers ~2.5x the area (main 24 -> 60, zoom 44 -> 90 pt^2) and a
# darker "stays dry" grey, so shape and state read at poster distance
DRY = "#757575"
BIG_MAIN, BIG_ZOOM = 60, 90


def assets(ax, a, big, flips=None):
    """Sites by state (colour) and kind (shape: square = plant, circle = substation)."""
    for kind, mk in SHAPE.items():
        k = a[a.klass == kind]
        sz = (1.25 if kind == "plant" else 1.0) * big
        nc = k[k.state == "not_computed"]
        ax.scatter(
            nc.x,
            nc.y,
            s=sz * 0.8,
            marker="x",
            color="#444444",
            linewidths=1.6,
            zorder=3,
        )
        dry = k[k.state.isin(["dry", "on_water"])]
        ax.scatter(
            dry.x,
            dry.y,
            s=sz,
            marker=mk,
            color=DRY,
            edgecolor="white",
            linewidth=0.8,
            zorder=4,
        )
        wet = k[k.state == "wet"]
        ax.scatter(
            wet.x,
            wet.y,
            s=sz,
            marker=mk,
            color=C["wet"],
            edgecolor="black",
            linewidth=0.6,
            zorder=5,
        )
        if flips is not None and len(flips):
            f = flips[flips.klass == kind]
            ax.scatter(
                f.x,
                f.y,
                s=sz * 3.0,  # 12-02: was 4.5 at the old marker size
                marker=mk,
                facecolor="none",
                edgecolor="black",
                linewidth=2.0,
                zorder=6,
            )


TAGS = {"2012": "v201_2012bed", "2026": "v201_2026bed"}
WET15 = {
    "2012": MAPS
    / "nj2w_bed2012__p4-premier+struct-cohansey-checkvalve+weir-dikes-levees+weir-seabright__wet15.tif",
    "2026": MAPS
    / (
        "nj2w_bed2026__p4-premier+struct-cohansey-checkvalve+weir-dikes-levees+weir-nwbulkhead+"
        "weir-seabright__wet15.tif"
    ),
}
G_MAIN, G_ZOOM = 8, 2  # 15 m cells shown at 120 m (state maps) and 30 m (zoom)


def scalebar(ax, x, y, km):
    ax.plot(
        [x, x + km * 1e3], [y, y], color="black", lw=4, solid_capstyle="butt", zorder=9
    )
    ax.text(
        x + km * 500,
        y + 1500,
        f"{km} km",
        ha="center",
        va="bottom",
        fontsize=FS,
        zorder=9,
    )


def headline(ax, title):
    """Panel title in the empty ocean, lower right (12-01: no counts on the maps)."""
    ax.text(
        0.97,
        0.03,
        title,
        transform=ax.transAxes,
        ha="right",
        va="bottom",
        fontsize=FS + 2,
        weight="bold",
        zorder=10,
    )


def main():
    apply()
    a12, f12 = load(TAGS["2012"])
    a26, f26 = load(TAGS["2026"])
    ch = pd.read_csv(MAPS / "power_changes.csv", index_col="asset")
    for a in (a12, a26):
        a["state"] = a.state.replace({"on_water": "dry"})
    tot = int(a26.state.isin(["wet", "dry"]).sum())
    n12, n26 = int((a12.state == "wet").sum()), int((a26.state == "wet").sum())
    print(
        f"of {tot}: 2012 ground {n12}, 2026 ground {n26}; changes {len(ch)} "
        f"(to dry {(ch.state_2026 == 'dry').sum()}, to wet {(ch.state_2026 == 'wet').sum()})"
    )
    states = gpd.read_file(f"zip://{CENSUS / 'cb_2023_us_state_500k.zip'}").to_crs(
        32618
    )
    states = states[states.STUSPS.isin(["NJ", "NY", "PA", "DE", "MD", "CT"])]
    # Poster slot (P3): 18.8 x 12.8 in. Two full-height maps; the extent is widened (PA to the west, ocean to the
    # east) to fill the slot, and the empty corners carry the zoom (a, NW), the legend (b, NW) and the counts (SE).
    W, H, gap = 14.0, 9.5, 0.2
    mw = (W - gap) / 2
    y0, y1 = float(f26["act_y"].min()) - 4e3, float(f26["act_y"].max()) + 4e3
    x0, x1 = float(f26["act_x"].min()) - 4e3, float(f26["act_x"].max()) + 4e3
    extra = mw / H * (y1 - y0) - (x1 - x0)
    ext = (x0 - 0.65 * extra, x1 + 0.35 * extra, y0, y1)
    km_in = H / ((y1 - y0) / 1e3)  # inches per km
    rings = ch.index
    panels = {}
    for i, (k, a, f, title, n) in enumerate(
        [
            ("2012", a12, f12, "2012 Topography", n12),
            ("2026", a26, f26, "Current Topography", n26),
        ]
    ):
        if i == 0:
            fig = plt.figure(figsize=(W, H))
        ax = fig.add_axes([i * (mw + gap) / W, 0, mw / W, 1])
        basemap(ax, ext, states)
        with rasterio.open(WET15[k]) as r:
            cls, tr = r.read(1), r.transform
        shade15(ax, f, cls, tr, ext, G_MAIN)
        assets(ax, a, BIG_MAIN, a.loc[a.index.intersection(rings)])
        headline(ax, title)
        ax.text(
            0.02,
            0.012,
            "ab"[i],
            transform=ax.transAxes,
            ha="left",
            va="bottom",
            fontsize=FS + 8,
            weight="bold",
            zorder=10,
        )
        panels[k] = (ax, f, cls, tr, a)
    ax, f, cls, tr, a = panels["2012"]
    scalebar(ax, ext[0] + 40e3, ext[2] + 8e3, 25)
    # (c) Newark Bay / Hudson zoom of today's ground, inset in b's own empty NW corner (PA)
    ax26 = panels["2026"][0]
    ax26.add_patch(
        Rectangle(
            (ZOOM[0], ZOOM[2]),
            ZOOM[1] - ZOOM[0],
            ZOOM[3] - ZOOM[2],
            fill=False,
            edgecolor="black",
            lw=2.0,
            zorder=8,
        )
    )
    ax26.text(
        ZOOM[0] - 1500,
        ZOOM[3],
        "c",
        ha="right",
        va="top",
        fontsize=FS + 4,
        weight="bold",
        zorder=8,
    )
    zw = 2.95
    zh = zw * (ZOOM[3] - ZOOM[2]) / (ZOOM[1] - ZOOM[0])
    az = fig.add_axes([(mw + gap + 0.08) / W, (H - zh - 0.08) / H, zw / W, zh / H])
    _, f26_, cls26, tr26, _ = panels["2026"]
    basemap(az, ZOOM, states)
    shade15(az, f26_, cls26, tr26, ZOOM, G_ZOOM)
    assets(az, a26, BIG_ZOOM, a26.loc[a26.index.intersection(rings)])
    for s_ in az.spines.values():
        s_.set_linewidth(2.0)
    az.text(
        0.03,
        0.975,
        "c",
        transform=az.transAxes,
        ha="left",
        va="top",
        fontsize=FS + 4,
        weight="bold",
        zorder=10,
        bbox=dict(boxstyle="square,pad=0.15", fc="white", ec="none", alpha=0.85),
    )
    scalebar(az, ZOOM[1] - 13e3, ZOOM[2] + 2.5e3, 10)
    covered = a26[
        (a12.x < ext[0] + (zw + 0.2) / km_in * 1e3)
        & (a12.y > ext[3] - (zh + 0.2) / km_in * 1e3)
    ]
    print(
        "assets of a under the inset:",
        list(covered.index),
        "| state",
        covered.state.value_counts().to_dict(),
    )

    # legend in a's empty NW corner
    handles = [
        Line2D(
            [],
            [],
            marker="o",
            ls="",
            color=C["wet"],
            mec="black",
            ms=15,
            label="Floods (≥ 0.15 m)",
        ),
        Line2D(
            [],
            [],
            marker="o",
            ls="",
            color=DRY,
            mec="white",
            ms=15,
            label="Stays dry",
        ),
        Line2D(
            [],
            [],
            marker="s",
            ls="",
            mfc="white",
            mec="black",
            mew=1.6,
            ms=14,
            label="Power plant",
        ),
        Line2D(
            [],
            [],
            marker="o",
            ls="",
            mfc="white",
            mec="black",
            mew=1.6,
            ms=14,
            label="Substation",
        ),
        Line2D(
            [],
            [],
            marker="o",
            ls="",
            mfc="none",
            mec="black",
            mew=2.0,
            ms=18,
            # 12-02: say the direction, so 12 changes read as the text's net -10
            label=(
                f"Changed a → b ({(ch.state_2026 == 'dry').sum()} dry, "
                f"{(ch.state_2026 == 'wet').sum()} flooded)"
            ),
        ),
        Line2D(
            [],
            [],
            marker="x",
            ls="",
            color="#444444",
            ms=12,
            mew=2,
            label="Not computed",
        ),
        Patch(facecolor=FLOOD, label="Modeled Sandy flood"),
        Line2D([], [], color="#555555", ls="--", lw=1.8, label="Edge of the model"),
    ]
    panels["2012"][0].legend(
        handles=handles,
        loc="upper left",
        bbox_to_anchor=(0.02, 0.995),
        fontsize=LEG_FS,
        frameon=True,
        framealpha=0.9,
        edgecolor="none",
        borderaxespad=0.0,
        labelspacing=0.12,
        handlelength=1.2,
        handletextpad=0.4,
        borderpad=0.2,
    )
    for kind in SHAPE:
        print(
            kind,
            "2012 wet",
            int(((a12.klass == kind) & (a12.state == "wet")).sum()),
            "| current wet",
            int(((a26.klass == kind) & (a26.state == "wet")).sum()),
        )
    assert (n12, n26, tot) == (62, 52, 186), (n12, n26, tot)
    save(fig, "fig_power")


if __name__ == "__main__":
    main()
