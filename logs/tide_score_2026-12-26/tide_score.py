"""The one tide score (README.md here). Read-only; prints tables, writes nothing.

    NJ_DOMAIN=nj3r_bed2012c python logs/tide_score_2026-12-26/tide_score.py run3=<dir> nj30=<dir> [2.x=<dir> ...]

The FIRST run is the reference the others are compared with. NJ_DOMAIN only supplies the observed gauges.
Per gauge: R = modelled / observed M2 range. Both series get the same least-squares fit (mean, straight trend, M2) at
the OBSERVED times, hours 13-38 of 28 Oct 2012 00:00. Gaps in a record stay gaps.
"""

import sys
from pathlib import Path

import netCDF4 as nc
import numpy as np
import pandas as pd

from nj_sfincs import domain
from nj_sfincs.validate.metrics import _obs_series

T0, WINDOW = np.datetime64("2012-10-28T00:00:00"), (13.0, 38.0)
M2_H = 12.4206  # hours
MIN_N, MIN_SPAN_H, MIN_RANGE_M = 40, 12.4, 0.2  # what a record needs to be scored
WORSE = 0.05  # flag: this much further from the observation than the reference run


def hours(t):
    return (np.asarray(t, "datetime64[s]") - T0) / np.timedelta64(1, "h")


def m2_range(h, v):
    w, x = 2 * np.pi / M2_H, h - h.mean()
    A = np.c_[np.ones_like(x), x, np.cos(w * h), np.sin(w * h)]
    c = np.linalg.lstsq(A, v, rcond=None)[0]
    return 2 * np.hypot(c[2], c[3])


def read_run(d):
    with nc.Dataset(Path(d) / "sfincs_his.nc") as f:
        names = [
            b"".join(np.ma.filled(r, b" ")).decode().strip()
            for r in f["station_name"][:]
        ]
        t = nc.num2date(
            f["time"][:], f["time"].units, only_use_cftime_datetimes=False
        )
        z = np.ma.filled(f["point_zs"][:].astype(float), np.nan)
    z[np.abs(z) > 50] = np.nan
    h = hours(t)
    if h[-1] < WINDOW[1]:
        raise SystemExit(f"{d}: output stops at hour {h[-1]:.1f}, the score needs 38")
    return h, dict(zip(names, z.T))


def main(argv):
    if not argv or any("=" not in a for a in argv):
        raise SystemExit(__doc__)
    runs = {k: read_run(d) for k, d in (a.split("=", 1) for a in argv)}
    ref, rows, out = next(iter(runs)), {}, []
    for g in domain.active().obs_gauges:
        o = _obs_series(g)
        if o is None:
            continue
        name = g.name.replace("usgs_tidal_", "").replace("noaa_", "")
        h, v = hours(o[0]), np.asarray(o[1], float)
        ok = np.isfinite(v) & (h >= WINDOW[0]) & (h <= WINDOW[1])
        h, v = h[ok], v[ok]
        if g.is_stormtide_sensor:
            out.append(f"{name} (storm sensor)")
            continue
        if len(h) < MIN_N or np.ptp(h) < MIN_SPAN_H:
            out.append(f"{name} (record too short)")
            continue
        obs = m2_range(h, v)
        if obs < MIN_RANGE_M:
            out.append(f"{name} (observed range {obs:.2f} m)")
            continue
        r = {"obs_m": obs, "to_h": h[-1]}
        for k, (mh, q) in runs.items():
            # a NaN in the model series makes the score NaN: it is never filled
            m = np.interp(h, mh, q[g.name]) if g.name in q else np.full(len(h), np.nan)
            bad = np.isnan(m).any()
            r["R " + k] = np.nan if bad else m2_range(h, m) / obs
            r["high " + k] = np.nan if bad else m.max() - v.max()
        rows[name] = r
    T = pd.DataFrame(rows).T
    pd.set_option("display.width", 250, "display.max_rows", 99)
    print(T.sort_values("R " + ref).round(2).to_string())
    print(f"\nnot scored ({len(out)}):", "; ".join(out))

    both = T[["R " + k for k in runs]].notna().all(axis=1)
    print(f"\n{len(T)} gauges; {int(both.sum())} have a value in every run, used below")
    if not both.all():
        print("  no value in some run:", ", ".join(T.index[~both]))
    S = T[both]
    for k in runs:
        miss = (S["R " + k] - 1).abs()
        print(f"TIDE SCORE {k}: mean |R - 1| = {miss.mean():.3f}; "
              f"within 10 %: {int((miss <= 0.1).sum())} of {len(S)}; "
              f"mean high-water error {S['high ' + k].mean():+.2f} m")  # fmt: skip
    for k in list(runs)[1:]:
        for col, off, lab in (("R ", 1, "range"), ("high ", 0, "high water")):
            d = (S[col + k] - off).abs() - (S[col + ref] - off).abs()
            w = d[d > WORSE].sort_values(ascending=False).round(2)
            print(f"{k}: {lab} further from observed than {ref} by > {WORSE}:",
                  ", ".join(f"{g} +{x}" for g, x in w.items()) or "none")  # fmt: skip


if __name__ == "__main__":
    main(sys.argv[1:])
