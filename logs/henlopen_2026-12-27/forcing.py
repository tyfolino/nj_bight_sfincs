"""3.0's against 2.x's forced level at the cape: the settings of the two test cuts, the nearest boundary points, and their levels hourly."""
import netCDF4, numpy as np
from pyproj import Transformer
W = "/scratch/tpj8/henlopen_2026-12-27/"; X, Y = Transformer.from_crs(4326, 32618, always_xy=True).transform(-75.0865, 38.7996); I = Transformer.from_crs(32618, 4326, always_xy=True)
K = {n: dict(tuple(s.strip() for s in l.split("=", 1)) for l in open(W + n + "/sfincs.inp") if "=" in l) for n in ("fill2", "x2")}
for k in sorted(set(K["fill2"]) | set(K["x2"])):
    if K["fill2"].get(k) != K["x2"].get(k): print("setting", k, "3.0:", K["fill2"].get(k), "| 2.x:", K["x2"].get(k))
for n in ("fill2", "x2"):
    with netCDF4.Dataset(W + n + "/sfincs_netbndbzsbzifile.nc") as b:
        if n == "fill2": print({v: b[v].shape for v in b.variables})
        x, y = (np.asarray(b[v][:], float).ravel() for v in ("x", "y")); t = np.asarray(b["time"][:], float); v = "zs" if "zs" in b.variables else [q for q in b.variables if q.startswith("bzs") or q.startswith("zs")][0]; Z = np.asarray(b[v][:], float); Z = Z if Z.shape[0] == t.size else Z.T
        d = np.hypot(x - X, y - Y); o = np.argsort(d)[:5]; print(n, "points", x.size, b["time"].units, [(round(float(d[i]) / 1000, 1), *(round(float(q), 3) for q in I.transform(x[i], y[i]))) for i in o])
        f = {"s": 1, "m": 60, "h": 3600, "d": 86400}[b["time"].units[0]]; from datetime import datetime; import re
        t0 = datetime.fromisoformat(re.search(r"since (\S+ ?\S*)", b["time"].units)[1].strip()); h = t * f / 3600 + (t0 - datetime(2012, 10, 28)).total_seconds() / 3600
        for i in o[:3]: print("   ", round(float(d[i]) / 1000, 1), "km:", np.round(np.interp(np.arange(18, 31), h, Z[:, i]), 2).tolist())
