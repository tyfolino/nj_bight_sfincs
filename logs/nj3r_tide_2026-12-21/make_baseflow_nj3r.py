"""Constant 'normal weather' river flow per nj3r source (2026-12-21), the nj2 rule unchanged.

= logs/baseflow_2026-11-27/make_baseflow.py on nj3r's 65 sources, with the 11-29 big-rivers rule
(BASEFLOW_MIN_M3S = 5: a source keeps its window median when it is >= 5 m3/s, else 0; user 11-29).
q_window_median = median of USGS daily means (00060) on Oct 12 .. Nov 13 of every year 1990-2025.
Daily files: logs/baseflow_2026-11-27/nwis/dv_<site>.rdb (nj2's 57 shared gauges) or ./nwis/ (the 8 new ones).
A site with < 365 window days falls back to the Sandy pre-storm value (flagged).
Sources and their order: the staged nj3r source file; gauge ids: usgs_sandy_discharge_nj3r_iv.nc (same order,
checked by position). Writes data/nj3r_design/baseflow/baseflow_normalweather_bigrivers_nj3r.csv.
Run:  python -I make_baseflow_nj3r.py <repo>
"""

import sys
from pathlib import Path

import numpy as np
import pandas as pd
import xarray as xr
from pyproj import Transformer

repo = Path(sys.argv[1])
here = repo / "logs/nj3r_tide_2026-12-21"
tpl = xr.open_dataset(
    repo / "experiments/nj3r_bed2012b/p4-nowaves+river-iv+struct-registry2012/sfincs_netsrcdisfile.nc"
)
sandy = xr.open_dataset(repo / "data/nj3r_design/discharge/usgs_sandy_discharge_nj3r_iv.nc")
ids = ["%08d" % int(i) for i in sandy["index"].values]
assert len(ids) == tpl.sizes["stations"] == 65
# same order: the gauge lon/lat in the Sandy file vs the staged source x/y (sources sit <= 500 m from gauges)
x, y = Transformer.from_crs(4326, 32618, always_xy=True).transform(sandy.lon.values, sandy.lat.values)
d = np.hypot(x - tpl.x.values, y - tpl.y.values)
print(f"gauge -> source distance by position: max {d.max():.0f} m, median {np.median(d):.0f} m")
assert d.max() < 1000, "source order differs from the gauge file's"
CFS = 0.028316846592
MIN = 5.0
rows = []
for k, site in enumerate(ids):
    f = repo / "logs/baseflow_2026-11-27/nwis" / f"dv_{site}.rdb"
    if not f.exists():
        f = here / "nwis" / f"dv_{site}.rdb"
    df = pd.read_csv(f, sep="\t", comment="#", dtype=str)
    df = df[df["site_no"] == site].reset_index(drop=True)
    c = [c for c in df.columns if c.endswith("00060_00003")]
    s = (
        pd.Series(
            pd.to_numeric(df[c[0]], errors="coerce").values * CFS,
            index=pd.to_datetime(df["datetime"], format="%Y-%m-%d"),
        )
        if c
        else pd.Series(dtype=float)
    ).dropna()
    s = s[(s.index.year >= 1990) & (s.index.year <= 2025)]
    md = s.index.month * 100 + s.index.day
    w = s[(md >= 1012) & (md <= 1113)]
    pre = float(sandy.discharge.sel(time=slice("2012-10-26", "2012-10-26")).values[:, k].mean())
    qw = float(w.median()) if len(w) else np.nan
    full, src = (qw, "median daily Oct12-Nov13 1990-2025") if len(w) >= 365 else (pre, "FALLBACK Sandy pre-storm 10-26")
    used = full if full >= MIN else 0.0
    if full < MIN:
        src = f"set to 0 (< {MIN:g} m3/s; the nj2 big-rivers rule, user 11-29)"
    rows.append(
        dict(
            station=k, site=site, x=float(tpl.x.values[k]), y=float(tpl.y.values[k]),
            q_window_median=round(qw, 3) if qw == qw else np.nan,
            q_all_median=round(float(s.median()), 3) if len(s) else np.nan,
            q_sandy_prestorm=round(pre, 3), q_used=round(used, 3), n_window_days=len(w),
            first_year=int(s.index.year.min()) if len(s) else 0, source=src, q_full=round(full, 3),
        )
    )
t = pd.DataFrame(rows)
out = repo / "data/nj3r_design/baseflow/baseflow_normalweather_bigrivers_nj3r.csv"
out.parent.mkdir(exist_ok=True)
t.to_csv(out, index=False)
print(t.drop(columns=["x", "y"]).to_string())
print(f"\nkept (q_used > 0): {(t.q_used > 0).sum()} sources, sum {t.q_used.sum():.1f} m3/s -> {out}")
