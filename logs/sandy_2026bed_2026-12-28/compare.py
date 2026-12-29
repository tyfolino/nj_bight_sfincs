"""Peak water level, 2026 bed minus 2012 bed: every cell wet in both, and every gauge. Light: no ground rasters."""
import netCDF4, numpy as np
A, B = "experiments/nj30_bed2026/p4-nowaves+river-iv+struct-registry2026", "experiments/nj30_bed2012/p4-nowaves+river-iv+struct-registry2012"
pk = lambda d: np.nanmax(np.ma.filled(netCDF4.Dataset(d + "/sfincs_map.nc")["zsmax"][:].astype(float), np.nan), 0).ravel()
a, b = pk(A), pk(B); k = np.isfinite(a) & np.isfinite(b); d = (a - b)[k]
print(f"cells wet in both {k.sum()}, only 2026 {(np.isfinite(a) & ~np.isfinite(b)).sum()}, only 2012 {(~np.isfinite(a) & np.isfinite(b)).sum()}; change p1/p50/p99 {np.percentile(d, [1, 50, 99]).round(3)} m; |change| > 5 cm {(abs(d) > .05).sum()}, > 25 cm {(abs(d) > .25).sum()}")
def g(d):
    n = netCDF4.Dataset(d + "/sfincs_his.nc"); names = ["".join(c.decode() if isinstance(c, bytes) else str(c) for c in np.ma.filled(r, b"")).strip() for r in n["station_name"][:]]
    z = np.ma.filled(n["point_zs"][:].astype(float), np.nan); return dict(zip(names, np.nanmax(z, 0)))
p, q = g(A), g(B); r = sorted(((p[n] - q[n], n, q[n], p[n]) for n in p if n in q and np.isfinite(p[n] - q[n])), key=lambda t: -abs(t[0]))
print("gauges", len(r), "| median change %.3f m" % np.median([t[0] for t in r])); [print(f"  {n:45s} 2012 {x:.2f}  2026 {y:.2f}  {c:+.3f} m") for c, n, x, y in r[:20]]
