"""Where the storm cuts differ most: gauges, then the largest zsmax cells. python where.py"""
import netCDF4, numpy as np
R = "/scratch/tpj8/engine_gate/gpu_waves_2026-12-28"
def g(r, n, v):
    a = np.ma.filled(netCDF4.Dataset(f"{R}/{r}/{n}")[v][:].astype(float), np.nan); return np.where(abs(a) > 1e5, np.nan, a)
h = netCDF4.Dataset(f"{R}/nv16/sfincs_his.nc"); nm = ["".join(x.decode() for x in r if x).strip() for r in np.ma.filled(h["station_name"][:], b"")]
m = netCDF4.Dataset(f"{R}/nv16/sfincs_map.nc"); print("map variables:", [k for k in m.variables if "face" in k or k in ("x", "y", "zb")]); print("gauge series shape", h["point_zs"].shape)
for a, b in (("gpu", "nv16"), ("nv16", "nv16_null"), ("gf64", "nv64")):
    d = abs(g(a, "sfincs_his.nc", "point_zs") - g(b, "sfincs_his.nc", "point_zs")); w = np.nanmax(np.where(np.isfinite(d), d, -1), 0)
    o = np.argsort(-w)[:8]; print(f"== {a} vs {b}: gauges over 1 mm {int((w > 1e-3).sum())}, over 5 cm {int((w > .05).sum())} of {(w >= 0).sum()}"); print("  " + "; ".join(f"{nm[i]} {w[i] * 1000:.2f} mm" for i in o))
    A, B = (np.nanmax(np.where(np.isfinite(q), q, -99), 0) for q in (g(a, "sfincs_map.nc", "zsmax"), g(b, "sfincs_map.nc", "zsmax")))
    e = np.where((A > -90) & (B > -90), abs(A - B), 0); print("  peak level, cells over 1 cm", int((e > .01).sum()), "over 5 cm", int((e > .05).sum()), "over 25 cm", int((e > .25).sum()), "of", int(((A > -90) & (B > -90)).sum()))
    k = [v for v in m.variables if v.endswith("face_x")]; x, y = (np.asarray(m[k[0][:-1] + c][:]) for c in "xy") if k else (np.arange(e.size), np.arange(e.size)); o = np.argsort(-e)[:6]
    print("  " + "; ".join(f"({x[i]:.0f},{y[i]:.0f}) {e[i]:.3f} m level {A[i]:.2f}" for i in o))
