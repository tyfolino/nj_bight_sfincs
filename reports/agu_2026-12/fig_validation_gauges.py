"""AGU poster: observed vs modelled water level at four INTERIOR gauges, Sandy, 28-31 Oct 2012.

One gauge per water body, each far from the forced storm-tide boundary (user 12-01: "away from the
NACCS boundary forcing"), full continuous record through the crest: Newark Bay (USGS), Barnegat Bay at
Mantoloking (USGS, behind the barrier island), mid Delaware Bay (NOAA Ship John Shoal) and the tidal
Delaware River at Philadelphia (NOAA, ~130 km above the forced bay mouth).

    NJ_DOMAIN=nj2w_bed2012 PYTHONPATH=$PWD python reports/agu_2026-12/fig_validation_gauges.py

Model 2.0.1 (2012 bed) premier from its ``sfincs_his.nc`` (10-min points), the waves-off twin
dashed, and the observed series the scorer reads (``validate.metrics._obs_series``: same files,
same documented offsets). Gaps wider than the scorer's tolerance stay gaps. Peak errors are
the row's keys via ``scores/gauge_per_gauge_rainon.csv`` (not recomputed). Print size 19.9 x 7.8 in (the poster slot).
"""

import os
import sys
from pathlib import Path

import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import xarray as xr

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from fig_validation_style import C, apply, save  # noqa: E402

os.environ.setdefault("NJ_DOMAIN", "nj2w_bed2012")
from nj_sfincs import domain  # noqa: E402
from nj_sfincs.validate.metrics import _obs_series  # noqa: E402

REPO = HERE.parents[1]
EXP = REPO / "experiments/nj2w_bed2012"
RUN = EXP / "p4-premier+struct-cohansey-checkvalve+weir-dikes-levees+weir-seabright"
TWIN = EXP / "p4-nowaves+struct-cohansey-checkvalve+weir-dikes-levees+weir-seabright"
GAUGES = [
    ("usgs_tidal_newark_bay", "Newark Bay"),
    ("usgs_tidal_mantoloking", "Barnegat Bay, Mantoloking"),
    ("noaa_ship_john_shoal", "Delaware Bay, Ship John Shoal"),
    ("noaa_philadelphia", "Delaware River, Philadelphia"),
]
T0, T1 = pd.Timestamp("2012-10-28 12:00"), pd.Timestamp("2012-10-31 00:00")
MINUS = "−"
MODEL = C["model"]


def his(run: Path, name: str):
    with xr.open_dataset(run / "sfincs_his.nc") as h:
        names = [
            n.decode().strip() if isinstance(n, bytes) else str(n).strip()
            for n in h["station_name"].values
        ]
        s = h["point_zs"].isel(stations=names.index(name))
        return pd.Series(
            np.asarray(s.values, float), index=pd.to_datetime(h["time"].values)
        )


def obs(name: str) -> pd.Series:
    g = next(x for x in domain.active().obs_gauges if x.name == name)
    t, v = _obs_series(g)
    s = pd.Series(v, index=pd.to_datetime(t)).dropna()
    s = s[(s.index >= T0) & (s.index <= T1)]
    dt = s.index.to_series().diff().dt.total_seconds()
    tol = max(3 * float(np.nanmedian(dt)), 1800.0)
    gaps = s.index[dt > tol]
    if len(gaps):
        s = pd.concat([s, pd.Series(np.nan, index=gaps - pd.Timedelta(seconds=1))])
    return s.sort_index()


def main():
    tab = pd.read_csv(HERE / "scores/gauge_per_gauge_rainon.csv").set_index("gauge")
    apply()
    fig, axes = plt.subplots(2, 2, figsize=(19.9, 7.8), sharex=True)
    fig.subplots_adjust(
        left=0.072, right=0.99, top=0.86, bottom=0.105, hspace=0.10, wspace=0.09
    )
    for ax, (n, label) in zip(axes.ravel(), GAUGES):
        o, m, w = obs(n), his(RUN, n), his(TWIN, n)
        sel = (m.index >= T0) & (m.index <= T1)
        ax.plot(
            w.index[sel], w.values[sel], color="0.55", lw=2.5, ls=(0, (4, 3)), zorder=2
        )
        ax.plot(m.index[sel], m.values[sel], color=MODEL, lw=4.0, zorder=3)
        ax.plot(o.index, o.values, color="k", lw=3.0, zorder=4)
        r = tab.loc[n]
        if r.basis == "not_scored" and r.record_ends:
            end = pd.Timestamp(r.record_ends)
            ax.plot(
                [end],
                [float(o[o.index <= end].dropna().iloc[-1])],
                "x",
                color="k",
                ms=22,
                mew=4,
                zorder=5,
            )
            sub = "gauge failed  \u00d7"
        else:
            sub = f"peak error {float(r.peak_err_m):+.2f} m".replace("-", MINUS)
        ax.text(
            0.03,
            0.93,
            label,
            transform=ax.transAxes,
            va="top",
            ha="left",
            fontsize=25,
            fontweight="bold",
        )
        ax.text(
            0.03,
            0.72,
            sub,
            transform=ax.transAxes,
            va="top",
            ha="left",
            fontsize=24,
            color=C["ink2"],
        )
        ax.tick_params(labelsize=24)
        ax.set_xlim(T0, T1)
        lo = np.nanmin(np.r_[o.values, m.values[sel]])
        ax.set_ylim(np.floor(lo), 4.5)
        ax.set_yticks(np.arange(np.floor(lo) + (np.floor(lo) % 2), 4.6, 2.0))
        ax.xaxis.set_major_locator(mdates.DayLocator())
        # no label on the last tick (31 Oct sat on the panel edge and ran into the
        # neighbour's y labels); the tick itself stays
        ax.xaxis.set_major_formatter(
            plt.FuncFormatter(
                lambda x, _: (
                    ""
                    if mdates.num2date(x).replace(tzinfo=None) >= T1
                    else mdates.num2date(x).strftime("%-d Oct")
                )
            )
        )
    for ax in axes[:, 0]:
        ax.set_ylabel("m NAVD88", fontsize=26)
    h = [
        plt.Line2D([], [], color="k", lw=3.0, label="Observed"),
        plt.Line2D([], [], color=MODEL, lw=4.0, label="Model"),
        plt.Line2D(
            [], [], color="0.55", lw=2.5, ls=(0, (4, 3)), label="Model, no waves"
        ),
    ]
    fig.legend(
        handles=h,
        loc="upper center",
        ncol=3,
        frameon=False,
        fontsize=25,
        bbox_to_anchor=(0.53, 1.015),
        handlelength=2.2,
        columnspacing=1.8,
    )
    save(fig, "fig_validation_gauges")


if __name__ == "__main__":
    main()
