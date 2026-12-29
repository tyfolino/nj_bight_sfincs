"""python cmp.py A B title: largest and typical difference per variable, map and gauges (faces wet in both)."""
import sys, netCDF4, numpy as np
A, B, t = sys.argv[1:4]; print("==", t)
def f(d, n, v):
    x = netCDF4.Dataset(f"{d}/{n}")[v]; a = np.ma.filled(x[:].astype(float), np.nan); return np.where(abs(a) > 1e5, np.nan, a)
for n, vs in (("sfincs_map.nc", "zsmax zs hm0 hm0ig hm0_ig"), ("sfincs_his.nc", "point_zs point_hm0 point_hm0_ig")):
    have = netCDF4.Dataset(f"{A}/{n}").variables
    for v in vs.split():
        if v not in have: continue
        a, b = f(A, n, v), f(B, n, v); k = np.isfinite(a) & np.isfinite(b); d = abs(a - b)[k]
        if d.size: print(f"  {v:12s} n {d.size:>10d}  same {100 * np.mean(d == 0):5.1f}%  p50 {np.percentile(d, 50):.1e}  p99 {np.percentile(d, 99):.1e}  p99.9 {np.percentile(d, 99.9):.1e}  max {d.max():.1e}  max|A| {np.nanmax(abs(a)):.2f}  one-sided {int((np.isfinite(a) ^ np.isfinite(b)).sum())}")
