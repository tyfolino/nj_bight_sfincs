"""Read the nj3r 0 ft tide-only run (2026-12-22): python logs/nj3r_tide_2026-12-21/read_tide.py  (~20 s)

1. NOAA stations: model vs NOAA harmonic predictions (noaa_pred/, datum MSL) over the same 28 days, 10-15 -> 11-12:
   mean high / mean low above the series mean, range ratio, time shift (+ = model late), RMSE about the mean.
2. Every gauge: range over metrics.csv's own 24 h pre-storm window: observed, this run, run 3 (nj3r_bed2012c waves-off storm) and
   2.x. The observed one holds real weather, the tide run does not. Writes read_tide.csv / read_tide.txt here.
"""
from pathlib import Path

import numpy as np
import pandas as pd
import xarray as xr
from scipy.signal import find_peaks

import nj_sfincs  # noqa: F401

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
RUN = ROOT / "experiments/nj3r_bed2012b/river-baseflow5+struct-registry2012+tide-0ft-noaacuts+weir-normalweather"
ST = dict(sandy_hook=8531680, noaa_battery=8518750, noaa_bergen_point=8519483, noaa_atlantic_city=8534720, noaa_cape_may=8536110,
          noaa_lewes=8557380, noaa_brandywine_shoal=8555889, noaa_ship_john_shoal=8537121, noaa_reedy_point=8551910,
          noaa_delaware_city=8551762, noaa_marcus_hook=8540433, noaa_philadelphia=8545240, noaa_burlington=8539094, noaa_newbold=8548989)
out = open(HERE / "read_tide.txt", "w")


def say(*a):
    print(*a)
    print(*a, file=out)


d = xr.open_dataset(RUN / "sfincs_his.nc")
nm = [s.decode().strip() for s in d.station_name.values]
z = pd.DataFrame(d.point_zs.values, index=pd.DatetimeIndex(d.time.values), columns=nm)
say("run", z.index[0], "->", z.index[-1], "| any NaN column:", [c for c in nm if z[c].isna().any()])
i = z.index.get_indexer([pd.Timestamp("2012-11-12")])[0]
say("largest 10-min step across the restart, 11-11 23:30..11-12 00:30 vs the same hours a day before:",
    round(float(z.iloc[i - 3:i + 4].diff().abs().max().max()), 3), round(float(z.iloc[i - 147:i - 140].diff().abs().max().max()), 3))


def hl(s):
    a = s - s.mean()
    n = int(pd.Timedelta("8h") / (s.index[1] - s.index[0]))
    return a.iloc[find_peaks(a, distance=n)[0]].mean(), a.iloc[find_peaks(-a, distance=n)[0]].mean()


W = pd.date_range("2012-10-15", "2012-11-12", freq="6min")
rows = []
for n, sid in ST.items():
    p = pd.concat([pd.read_csv(HERE / f"noaa_pred/{sid}_{k}.csv", index_col=0, parse_dates=True).iloc[:, 0] for k in ("20121014", "20121030")])
    p = p.reindex(W).interpolate()
    m = pd.Series(np.interp(W.values.astype("datetime64[s]").astype(float), z.index.values.astype("datetime64[s]").astype(float), z[n]), W)
    (mh, ml), (ph, pl) = hl(m), hl(p)
    lags = range(-30, 31)
    c = [np.corrcoef(m.values[40:-40], p.shift(k).values[40:-40])[0, 1] for k in lags]
    rows.append((n, ph - pl, mh - ml, (mh - ml) / (ph - pl), mh - ph, ml - pl, 6 * lags[int(np.argmax(c))], np.sqrt((((m - m.mean()) - (p - p.mean())) ** 2).mean())))
N = pd.DataFrame(rows, columns=["gauge", "noaa_range", "model_range", "ratio", "dHigh", "dLow", "late_min", "rmse"])
say("\n1. NOAA predictions, 28 days (m)\n" + N.round(3).to_string(index=False))

import os

os.environ.setdefault("NJ_DOMAIN", "nj3r_bed2012b")
from nj_sfincs.validate.core import map_times, prestorm_window

run3 = ROOT / "experiments/nj3r_bed2012c/p4-nowaves+river-iv+struct-registry2012"
t0, t1 = (pd.Timestamp(t) for t in prestorm_window(map_times(run3), 24.0))
A = pd.read_csv(ROOT / "experiments/nj3r_bed2012c/metrics.csv")
B = pd.read_csv(ROOT / "experiments/nj2w_bed2012_final/metrics.csv")
key = [c for c in A if A[c].astype(str).str.contains("nowaves").any()][0]
a = A[A[key].astype(str).str.contains("p4-nowaves")].iloc[-1]
b = B[B[key].astype(str).str.contains("p4-nowaves")].iloc[-1]
w = z[(z.index >= t0) & (z.index <= t1)]
rows = []
for n in nm:
    o = a.get(f"tide_obs_range_{n}_m", np.nan)
    if pd.notna(o) and o > 0:
        r = w[n].max() - w[n].min()
        r3, r2 = (q.get(f"tide_mod_range_{n}_m", np.nan) for q in (a, b))
        rows.append((n, o, r, r3, r2, r / o, r3 / o, r2 / o))
G = pd.DataFrame(rows, columns=["gauge", "obs", "tide_run", "run3", "v2x", "tide/obs", "run3/obs", "2x/obs"]).sort_values("tide/obs")
say(f"\n2. range over {t0} -> {t1} (m)\n" + G.round(2).to_string(index=False))
G.merge(N, on="gauge", how="left").to_csv(HERE / "read_tide.csv", index=False)
