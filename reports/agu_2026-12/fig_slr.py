"""AGU poster: how many NJ power sites flood, Sandy vs a higher sea with no storm (Model 2.0.1). -> fig_slr.{png,pdf}

    python reports/agu_2026-12/fig_slr.py        (plotting only; CSV reads)

One denominator: the 186 NJ power plants + substations Model 2.0.1 computes (wet / dry / on_water in both Sandy runs).
"Floods" = any normally-dry pixel of the footprint >= 0.15 m under water (exposure_poster.py's rule, both kinds of run).
* Sandy, 2012 Topography / Current Topography: reports/poster_2026-11-13/exposure/v201_{2012,2026}bed_assets.csv
* +0.6 m / +1.2 m: still water at VDatum MHHW + 0.61 / 1.22 m, sea-connected, no storm, today's ground (PRELIMINARY:
  the 11-22 normal-weather weir file, the base 2026 bed), re-counted by maps/slr_recount.py -> maps/slr_*_assets.csv
(b) where: the +0.6 m and +1.2 m sites on a small map.
12-01 (James's review): landscape 13.7 x 9.5 in, "Sea-level rise" (not "more sea"), "2012 / Current Topography",
plants vs substations (bar split by tone; map marker shape). STAP 2025 context for the labels (Kopp et al. 2025;
logs/slr_stap_2026-11-15/README.md): +0.6 m (2 ft) ~ the 2070 central estimate in every scenario; +1.2 m (4 ft) ~ the
top of the 2100 likely range, SSP2-4.5.
"""

import sys
from pathlib import Path

import geopandas as gpd
import matplotlib.pyplot as plt
import pandas as pd

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
MAPS = HERE / "maps"
sys.path.insert(0, str(MAPS))
from agu_style import FS, C, apply, save  # noqa: E402

EXP = ROOT / "reports/poster_2026-11-13/exposure"
CENSUS = ROOT / "logs/power_exposure_v11_2026-11-09/census/cb_2023_us_state_500k.zip"
COMPUTED = ("wet", "dry", "on_water")
# one role table (user 12-01): every bar counts sites that FLOOD = vermillion; 12-01 (James): bars split into power
# plants (full vermillion) + substations (light vermillion); on the map, SHAPE = kind (square = plant, circle =
# substation), a site wet at +0.6 m is filled, one wet only at +1.2 m is a vermillion ring
WET = C["wet"]
WET_LIGHT = "#F0AE80"  # vermillion #D55E00 mixed ~50 % with white: the substations' share of a bar
SHAPE = {"plant": "s", "substation": "o"}
LEG_FS = FS - 4


def main():
    apply()
    s12 = pd.read_csv(EXP / "v201_2012bed_assets.csv", index_col="asset")
    s26 = pd.read_csv(EXP / "v201_2026bed_assets.csv", index_col="asset")
    nj = s26[(s26.us_state == "NJ")]
    u = nj.index[nj.state.isin(COMPUTED)]
    assert set(u) == set(s12.index[(s12.us_state == "NJ") & s12.state.isin(COMPUTED)])
    p2 = pd.read_csv(MAPS / "slr_plus2ft_still_assets.csv", index_col="asset").loc[u]
    p4 = pd.read_csv(MAPS / "slr_plus4ft_still_assets.csv", index_col="asset").loc[u]
    assert p2.state.isin(COMPUTED).all() and p4.state.isin(COMPUTED).all()
    kind = nj.loc[u, "klass"]
    wet = {
        "s12": s12.loc[u].state == "wet",
        "s26": s26.loc[u].state == "wet",
        "p2": p2.state == "wet",
        "p4": p4.state == "wet",
    }
    n = {k: int(v.sum()) for k, v in wet.items()}
    split = {
        k: (int((v & (kind == "plant")).sum()), int((v & (kind == "substation")).sum()))
        for k, v in wet.items()
    }
    print("of", len(u), n, "| plants / substations:", split)
    assert len(u) == 186 and n == {"s12": 62, "s26": 52, "p2": 15, "p4": 31}, (
        len(u),
        n,
    )
    assert all(a + b == n[k] for k, (a, b) in split.items())
    assert set(p2.index[wet["p2"]]) <= set(p4.index[wet["p4"]]), (
        "+0.6 m wet should be in +1.2 m wet"
    )

    W, H = 13.7, 9.5  # the poster slot (12-01: landscape, Results 2 text removed)
    allu = nj.loc[u]
    ext = (
        allu.x.min() - 6e3,
        allu.x.max() + 6e3,
        allu.y.min() - 6e3,
        allu.y.max() + 6e3,
    )
    mh = H - 0.1
    mw = mh * (ext[1] - ext[0]) / (ext[3] - ext[2])
    bw = (
        W - mw - 0.35
    )  # inches: the bar block on the left; the map (full height, its own aspect) on the right
    fig = plt.figure(figsize=(W, H))
    # bar block: an axes in INCHES (x: counts, y: inches from the top)
    ax = fig.add_axes([0.15 / W, 0.0, (bw - 0.15) / W, 1.0])
    ax.set_ylim(H, 0)
    vmax = max(n.values())
    ax.set_xlim(0, vmax * 1.2)
    ax.axis("off")
    rows = [  # (heading or None, key, label)
        ("Hurricane Sandy", None, None),
        (None, "s12", "2012 Topography"),
        (None, "s26", "Current Topography"),
        ("High tide + sea-level rise", None, None),  # 12-02: the caption's term
        (None, "p2", "+0.6 m (≈ 2070)"),
        (None, "p4", "+1.2 m (≈ 2100, 83rd pct.)"),
    ]
    y = 0.55
    for head, k, lab in rows:
        if head:
            y += 0.15 if y > 1 else 0.0
            ax.text(0, y, head, ha="left", va="center", fontsize=FS + 2, weight="bold")
            y += 0.62
            continue
        ax.text(0, y, lab, ha="left", va="center", fontsize=FS)
        yb = y + 0.62
        pl, su = split[k]
        ax.barh(yb, pl, height=0.62, color=WET, edgecolor="none", zorder=2)
        ax.barh(
            yb, su, left=pl, height=0.62, color=WET_LIGHT, edgecolor="none", zorder=2
        )
        ax.text(
            n[k] + vmax * 0.03,
            yb,
            f"{n[k]}",
            ha="left",
            va="center",
            fontsize=FS + 14,
            weight="bold",
            zorder=3,
        )
        y = yb + 0.72
    # key + denominator
    from matplotlib.patches import Patch

    ax.legend(
        handles=[
            Patch(fc=WET, label="Power plants"),
            Patch(fc=WET_LIGHT, label="Substations"),
        ],
        loc="upper left",
        bbox_to_anchor=(0.0, 1 - (y + 0.05) / H),
        ncol=2,
        fontsize=LEG_FS,
        frameon=False,
        handlelength=1.2,
        columnspacing=1.2,
        borderaxespad=0.0,
        borderpad=0.0,
    )
    ax.text(
        0,
        y + 0.75,
        f"NJ sites that flood, of {len(u)} in the model",
        ha="left",
        va="top",
        fontsize=LEG_FS,
        color="0.25",
    )

    # map: where the sea-level-rise sites are
    states = gpd.read_file(f"zip://{CENSUS}").to_crs(32618)
    states = states[states.STUSPS.isin(["NJ", "NY", "PA", "DE", "MD"])]
    am = fig.add_axes([(W - mw - 0.05) / W, 0.05 / H, mw / W, mh / H])
    am.set_facecolor(C["water"])
    states.plot(ax=am, color=C["land"], edgecolor="#8C8C8C", lw=0.8, zorder=0)
    w2 = allu.index[wet["p2"].values]
    w4 = allu.index[wet["p4"].values].difference(w2)
    dry = allu.index.difference(w4).difference(w2)
    for kd, mk in SHAPE.items():
        sz = 1.3 if kd == "plant" else 1.0
        d = allu.loc[dry][allu.loc[dry].klass == kd]
        am.scatter(
            d.x,
            d.y,
            s=26 * sz,
            marker=mk,
            color=C["dry"],
            edgecolor="white",
            lw=0.4,
            zorder=2,
        )
        d = allu.loc[w4][allu.loc[w4].klass == kd]
        am.scatter(
            d.x,
            d.y,
            s=120 * sz,
            marker=mk,
            facecolor="white",
            edgecolor=WET,
            lw=3.0,
            zorder=3,
        )
        d = allu.loc[w2][allu.loc[w2].klass == kd]
        am.scatter(
            d.x,
            d.y,
            s=120 * sz,
            marker=mk,
            color=WET,
            edgecolor="black",
            lw=0.7,
            zorder=4,
        )
    am.set_xlim(ext[0], ext[1])
    am.set_ylim(ext[2], ext[3])
    am.set_aspect("equal")
    am.set_xticks([])
    am.set_yticks([])
    am.minorticks_off()
    from matplotlib.lines import Line2D

    h = [
        Line2D([], [], marker="o", ls="", ms=15, mfc=WET, mec="black", label="+0.6 m"),
        Line2D(
            [],
            [],
            marker="o",
            ls="",
            ms=15,
            mfc="white",
            mec=WET,
            mew=3.0,
            label="+1.2 m only",
        ),
        Line2D(
            [], [], marker="o", ls="", ms=8, mfc=C["dry"], mec="white", label="Neither"
        ),
        Line2D(
            [],
            [],
            marker="s",
            ls="",
            ms=13,
            mfc="white",
            mec="black",
            mew=1.6,
            label="Power plant",
        ),
        Line2D(
            [],
            [],
            marker="o",
            ls="",
            ms=13,
            mfc="white",
            mec="black",
            mew=1.6,
            label="Substation",
        ),
    ]
    am.legend(
        handles=h,
        loc="upper left",  # PA side of the map: no sites there
        fontsize=LEG_FS,
        frameon=True,
        framealpha=0.9,
        edgecolor="none",
        handletextpad=0.3,
        labelspacing=0.15,
        borderpad=0.3,
        borderaxespad=0.15,
        title="Floods at",
        title_fontsize=LEG_FS,
        alignment="left",
    )
    save(fig, "fig_slr")


if __name__ == "__main__":
    main()
