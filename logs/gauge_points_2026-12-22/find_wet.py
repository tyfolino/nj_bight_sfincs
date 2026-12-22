"""Nearest always-wet cell to each 3.0 gauge point that dries at low water (2026-12-22, ~1 min).

Rule: the nearest face that reads the full tide (high and low within TOL of the deep water nearby), its lowest ground at least a margin
(0.3 / 0.5 / 1.0 m, all printed) below low water, with every face within RING of it wet all day.
Low water: the calm spring day 2012-10-16 of the tide-only run (bed 2012b). Storm peak: run 3 (bed 2012c, waves off).
"""
from pathlib import Path

import netCDF4 as nc
import numpy as np
import pandas as pd
from pyproj import Transformer

import nj_sfincs  # noqa: F401
from nj_sfincs.domain import DOMAINS

HERE = Path(__file__).resolve().parent
EXP = HERE.parents[1] / "experiments"
TIDE = EXP / "nj3r_bed2012b/river-baseflow5+struct-registry2012+tide-0ft-noaacuts+weir-normalweather"
RUN3 = EXP / "nj3r_bed2012c/p4-nowaves+river-iv+struct-registry2012"
TOL, RING, REACH = 0.05, 40.0, 800.0


def opened(p):
    d = nc.Dataset(p)
    d.set_auto_mask(False)
    return d


dom = DOMAINS["nj3r_bed2012c"]
tr = Transformer.from_crs(4326, dom.epsg, always_xy=True)
s, m, r = opened(TIDE / "sfincs.nc"), opened(TIDE / "sfincs_map.nc"), opened(RUN3 / "sfincs_map.nc")
x, y, lev = (np.asarray(s[v][:]) for v in ("mesh2d_face_x", "mesh2d_face_y", "level"))
near = {}
for g in dom.obs_gauges:
    px, py = tr.transform(g.lon, g.lat)
    f = np.where((np.abs(x - px) < REACH) & (np.abs(y - py) < REACH))[0]
    d = np.hypot(x[f] - px, y[f] - py)
    o = np.argsort(d)
    near[g.name] = (f[o], d[o], px, py)
allf = np.unique(np.concatenate([v[0] for v in near.values()]))
t = np.array(nc.num2date(m["time"][:], m["time"].units, only_use_cftime_datetimes=False), "datetime64[s]")
k0 = int(np.searchsorted(t, np.datetime64("2012-10-16T00:00:00")))
Z = np.stack([np.asarray(m["zs"][k0 + i])[allf] for i in range(26)])
Z = np.where(np.abs(Z) > 50, np.nan, Z)
zb = np.asarray(m["zb"][:] if m["zb"].ndim == 1 else m["zb"][0])[allf]
zm = np.stack([np.asarray(r["zsmax"][i])[allf] for i in range(r["zsmax"].shape[0])])
zm = np.nanmax(np.where(np.abs(zm) > 50, np.nan, zm), axis=0)
zr = np.asarray(r["zb"][:] if r["zb"].ndim == 1 else r["zb"][0])[allf]
low, high = np.nanmin(Z, axis=0), np.nanmax(Z, axis=0)
bed = np.maximum(zb, zr)
rows = []
for n, (f, d, px, py) in near.items():
    p = np.searchsorted(allf, f)
    deep = p[(low[p] - bed[p]) >= 1.0][:50]
    own = p[0]
    rec = dict(gauge=n, bed=bed[own], range=high[own] - low[own], dries=low[own] - bed[own] < 0.05, high=high[own], peak=zm[own])
    if len(deep):
        ref_lo, ref_hi = np.median(low[deep]), np.median(high[deep])
        rec |= dict(deep_range=ref_hi - ref_lo, deep_high=ref_hi)
        full = (np.abs(low[p] - ref_lo) < TOL) & (np.abs(high[p] - ref_hi) < TOL)
        for mg in (0.3, 0.5, 1.0):
            for i in np.where(full & (low[p] - bed[p] >= mg))[0]:
                q = np.hypot(x[f] - x[f[i]], y[f] - y[f[i]]) < RING
                if (low[p[q]] - bed[p[q]] >= 0.05).all():
                    a = tr.transform(x[f[i]], y[f[i]], direction="INVERSE")
                    rec |= {f"move{mg}": d[i], f"bed{mg}": bed[p[i]], f"peak{mg}": zm[p[i]], f"lon{mg}": a[0], f"lat{mg}": a[1]}
                    break
    rows.append(rec)
R = pd.DataFrame(rows)
R.to_csv(HERE / "find_wet.csv", index=False)
bad = R[R.dries | (R.deep_range - R["range"] > 0.1)]
pd.set_option("display.width", 250)
print(bad[[c for c in R if c[:3] not in ("lon", "lat")]].round(2).to_string(index=False))
print(bad[["gauge"] + [c for c in R if c[:3] in ("lon", "lat")]].round(5).to_string(index=False))
