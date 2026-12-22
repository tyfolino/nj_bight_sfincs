"""Upper-Delaware Sandy peaks, 3.0 vs 2.x, waves off and on: peak level and time up the river from the his files (30 s)."""
import nj_sfincs  # noqa: F401
import glob, os
import netCDF4 as nc
import numpy as np
import pandas as pd
E = "experiments/"
R = {}
for d in ("nj3r_bed2012b", "nj3r_bed2012c", "nj2w_bed2012_final"):
    for p in sorted(glob.glob(E + d + "/p4-*")):
        if os.path.exists(p + "/sfincs_his.nc") and "era5" not in p:
            R[d[:13] + ("|" + ("off" if "nowaves" in p else "on") + ("|rainoff" if "rain-off" in p else ""))] = p
G = ["noaa_brandywine", "noaa_ship_john", "noaa_reedy", "noaa_delaware_city", "noaa_marcus", "noaa_philadelphia", "noaa_burlington", "noaa_newbold"]
out = {}
for k, p in R.items():
    h = nc.Dataset(p + "/sfincs_his.nc")
    n = ["".join(c.decode() if isinstance(c, bytes) else str(c) for c in np.ma.filled(r, b" ")).strip() for r in h["station_name"][:]]
    zs = np.ma.filled(h["point_zs"][:].astype(float), np.nan)
    t = np.asarray(h["time"][:]) / 3600
    row = {}
    for g in G:
        i = [j for j, q in enumerate(n) if q.startswith(g)][0]
        w = (t > 40) & (t < 66)
        z = pd.Series(zs[:, i]).rolling(5, center=True, min_periods=1).median().to_numpy()[w]
        j = int(np.nanargmax(z))
        row[g[5:]] = f"{z[j]:.2f}@{t[w][j]:.1f}"
    out[k] = row
print(pd.DataFrame(out).T.to_string())
for d in ("nj3r_bed2012c", "nj2w_bed2012_final"):
    p = R[d[:13] + "|off"]
    f = [q for q in glob.glob(p + "/sfincs_net*dis*.nc")][0]
    s = nc.Dataset(f); v = [q for q in s.variables if "dis" in q.lower()][0]
    q = np.ma.filled(s[v][:].astype(float), np.nan); x, y = np.asarray(s["x"][:]), np.asarray(s["y"][:])
    ax = 0 if q.shape[1] == len(x) else 1
    m = np.nanmean(q, axis=ax); o = np.argsort(-m)[:4]
    print(d, "sources", len(x), "| mean total", round(float(np.nansum(m))), "m3/s; largest:", [(int(x[i]), int(y[i]), round(float(m[i])), round(float(np.nanmax(q, axis=ax)[i]))) for i in o])
