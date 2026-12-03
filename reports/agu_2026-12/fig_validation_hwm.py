"""AGU poster: modelled vs observed Sandy peak water level at the USGS high-water marks.

    python reports/agu_2026-12/fig_validation_hwm.py     (reads a CSV; login node is fine)

Model 2.0.1, 2012 bed, premier (rain on): ``scores/hwm_per_mark_rainon.csv`` (written by
``scores/hwm_table.py``; its scored set reproduces the metrics.csv row exactly, n 163,
RMSE 0.318, bias -0.043). Drawn at print size: 20 x 15.1 in.
"""

import json
import sys
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.lines import Line2D
from matplotlib.patches import Patch

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from fig_validation_style import C, apply, save  # noqa: E402

MINUS = "\u2212"


def main():
    d = pd.read_csv(HERE / "scores/hwm_per_mark_rainon.csv", dtype={"hwm_id": str})
    d = d[d.scored].copy()
    s = json.loads((HERE / "scores/hwm_rainon.json").read_text())["all"]
    r = d.resid_m.to_numpy()
    assert len(r) == s["n"] == 163
    assert (
        abs(float(np.sqrt(np.mean(r**2))) - s["rmse_m"]) < 1e-6
    )  # the CSV IS the scored row

    apply()
    W, H = (
        10.4,
        10.05,
    )  # the poster slot (12-01: drawn at slot size, so 28 pt prints as 28 pt)
    fig = plt.figure(figsize=(W, H))
    side = 8.45  # square axes, inches
    ax = fig.add_axes([1.45 / W, 1.25 / H, side / W, side / H])
    lo, hi = 0.5, 4.75
    ax.fill_between(
        [lo, hi],
        [lo - 0.5, hi - 0.5],
        [lo + 0.5, hi + 0.5],
        color="0.90",
        lw=0,
        zorder=0,
    )
    ax.plot([lo, hi], [lo, hi], color="0.30", lw=2.5, zorder=1)
    # one colour, no regions (user 12-01): blue = the model, the poster's one role table
    col = C["model"]
    full, lake = d[~d.lake_outlet_blocked], d[d.lake_outlet_blocked]
    ax.scatter(
        full.obs_m,
        full.model_m,
        s=150,
        marker="o",
        c=col,
        edgecolors="white",
        linewidths=1.5,
        zorder=3,
    )
    ax.scatter(
        lake.obs_m,
        lake.model_m,
        s=150,
        marker="o",
        facecolors="white",
        edgecolors=col,
        linewidths=3.5,
        zorder=4,
    )
    handles = [
        Line2D(
            [],
            [],
            ls="none",
            marker="o",
            ms=20,
            mfc=col,
            mec="white",
            mew=1.5,
            label=f"USGS high-water mark ({len(full)})",
        ),
        Line2D(
            [],
            [],
            ls="none",
            marker="o",
            ms=20,
            mfc="white",
            mec=col,
            mew=3,
            label=f"Lake cut off from the\nsea in the model ({len(lake)})",
        ),
    ]
    handles.append(Line2D([], [], color="0.30", lw=2.5, label="1:1"))
    handles.append(Patch(fc="0.90", ec="none", label="\u00b10.5 m"))
    ax.set_xlim(lo, hi)
    ax.set_ylim(lo, hi)
    ax.set_aspect("equal")
    ticks = [1, 2, 3, 4]
    ax.set_xticks(ticks)
    ax.set_yticks(ticks)
    ax.set_xlabel("Observed high-water mark (m NAVD88)")
    ax.set_ylabel("Model peak water level (m NAVD88)")
    ax.legend(  # inside, upper left: the empty half above the 1:1 band
        handles=handles,
        loc="upper left",
        frameon=False,
        fontsize=28,
        handletextpad=0.35,
        labelspacing=0.45,
        borderaxespad=0.4,
        handlelength=1.2,
    )

    # the estimator + numbers are in the poster's number tile and footnote 1 (12-01: no small print here)
    save(fig, "fig_validation_hwm")


if __name__ == "__main__":
    main()
