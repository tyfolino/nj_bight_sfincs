"""Waves-on null band at the gauges/stations: peak water level of K run dirs (the premier + its null copies).

    python logs/paper_runs_2026-11-30/read_null_band.py <premier dir> <null dir> [<null dir> ...]

For every station in ``sfincs_his.nc``: the peak ``point_zs`` of each run, the spread (max - min) across the K runs,
each null's peak minus the premier's, and the first time any null departs from the premier by > 1 mm. Prints the
table (sorted by spread) and a summary (median / p90 / max spread). Reads only the his files (small); writes nothing.
The per-mark and CSI bands come from the scorer's metrics rows (metrics.csv) of the same runs.
"""

import sys

import numpy as np
import pandas as pd
import xarray as xr


def names(a):
    return [(x.decode() if isinstance(x, bytes) else str(x)).strip() for x in a]


def main(dirs):
    H = [xr.open_dataset(f"{d}/sfincs_his.nc") for d in dirs]
    t = pd.to_datetime(H[0].time.values)
    for h in H[1:]:
        assert (pd.to_datetime(h.time.values) == t).all(), "time axes differ"
    sn = names(H[0].station_name.values)
    for h in H[1:]:
        assert names(h.station_name.values) == sn, "stations differ"
    z = np.stack([h.point_zs.values for h in H])  # (run, time, station)
    pk = np.nanmax(z, axis=1)  # (run, station)
    d = np.abs(z[1:] - z[0][None]).max(axis=0)  # (time, station)
    first = []
    for j in range(len(sn)):
        k = np.where(d[:, j] > 1e-3)[0]
        first.append(t[k[0]] if k.size else pd.NaT)
    df = pd.DataFrame(
        {
            "station": sn,
            "peak_premier": pk[0],
            "spread": np.nanmax(pk, 0) - np.nanmin(pk, 0),
            **{f"d_null{i}": pk[i] - pk[0] for i in range(1, len(H))},
            "first_departure_gt_1mm": first,
        }
    ).sort_values("spread", ascending=False)
    pd.set_option("display.width", 220)
    print(df.to_string(index=False, float_format=lambda v: f"{v:+.3f}"))
    s = df.spread.dropna()
    print(
        f"\nK = {len(H)} runs, {len(s)} stations: peak spread median {s.median():.3f} m, p90 {s.quantile(0.9):.3f}, "
        f"max {s.max():.3f} ({df.station.iloc[0]})"
    )


if __name__ == "__main__":
    main(sys.argv[1:])
