"""Is a small tide at a gauge the gauge's own cell, or the water around it? (2026-12-22, ~40 s)

For one calm spring day (2012-10-16, hourly map): highest / lowest level at the gauge point (his), its face bed, and at the faces within
400 m that stay wet all day, deepest first. Observed lows are the 24 h pre-storm ones, so only ranges compare.
"""
from pathlib import Path

import netCDF4 as nc
import numpy as np
import pandas as pd
import xarray as xr

import nj_sfincs  # noqa: F401

HERE = Path(__file__).resolve().parent
RUN = HERE.parents[1] / "experiments/nj3r_bed2012b/river-baseflow5+struct-registry2012+tide-0ft-noaacuts+weir-normalweather"
GAUGES = ["noaa_battery", "sss_hoboken", "usgs_tidal_christina_newport", "usgs_tidal_christina_wilmington", "usgs_tidal_new_castle", "usgs_tidal_greenwich",
          "usgs_tidal_murderkill_frederica", "usgs_tidal_murderkill_bowers", "usgs_tidal_sluice_creek", "usgs_tidal_waretown", "usgs_tidal_barnegat_light"]
h = xr.open_dataset(RUN / "sfincs_his.nc")
nm = [s.decode().strip() for s in h.station_name.values]
px, py = (h[f"point_{c}"].values for c in "xy")
zh = pd.DataFrame(h.point_zs.values, index=pd.DatetimeIndex(h.time.values), columns=nm).loc["2012-10-16 00:00":"2012-10-17 01:00"]
zbp = h.point_zb.values
m = nc.Dataset(RUN / "sfincs_map.nc")
m.set_auto_mask(False)
s = nc.Dataset(RUN / "sfincs.nc")
s.set_auto_mask(False)
x, y, lev = (np.asarray(s[v][:]) for v in ("mesh2d_face_x", "mesh2d_face_y", "level"))
t = nc.num2date(m["time"][:], m["time"].units, only_use_cftime_datetimes=False)
k0 = int(np.searchsorted(np.array(t, "datetime64[s]"), np.datetime64("2012-10-16T00:00:00")))
idx = {}
for g in GAUGES:
    d = np.hypot(x - px[nm.index(g)], y - py[nm.index(g)])
    idx[g] = (np.where(d < 400)[0], d)
allf = np.unique(np.concatenate([v[0] for v in idx.values()]))
Z = np.stack([np.asarray(m["zs"][k0 + i])[allf] for i in range(26)])
Z = np.where(np.abs(Z) > 50, np.nan, Z)
zb = np.asarray(m["zb"][:] if m["zb"].ndim == 1 else m["zb"][0])[allf]
pos = {f: i for i, f in enumerate(allf)}
rows = []
for g, (f, d) in idx.items():
    j = nm.index(g)
    p = np.array([pos[i] for i in f])
    wet = np.isfinite(Z[:, p]).all(0) & ((Z[:, p] - zb[p]) > 0.05).all(0)
    q = p[wet][np.argsort(zb[p[wet]])][:5]
    ff = np.array([allf[i] for i in q])
    b = float(zbp[j] if zbp.ndim == 1 else zbp[0, j])
    rows.append((g, b, zh[g].max(), zh[g].min(), zh[g].max() - zh[g].min(), int(wet.sum()), np.median(zb[q]) if len(q) else np.nan,
                 np.nanmedian(Z[:, q].max(0)) if len(q) else np.nan, np.nanmedian(Z[:, q].min(0)) if len(q) else np.nan,
                 np.nanmedian(np.ptp(Z[:, q], axis=0)) if len(q) else np.nan, np.median(d[ff]) if len(q) else np.nan))
R = pd.DataFrame(rows, columns=["gauge", "bed", "high", "low", "range", "n_wet", "deep_bed", "deep_high", "deep_low", "deep_range", "dist_m"])
print(R.round(2).to_string(index=False))
R.to_csv(HERE / "near_gauge.csv", index=False)
