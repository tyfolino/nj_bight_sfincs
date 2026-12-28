"""One line per cut run: top speed (depth > 1 m) at the cape tip (< 1.5 km), at the run's own shore end (< 700 m), along the rest of the forced line near the cape
(cells within 600 m of a forced cell, > 1.5 km from tip and end, inside the 9 km disc), and peak level at Brandywine / Lewes. Hours since 10-28 00:00."""
import sys, numpy as np
from pyproj import Transformer
from scipy.spatial import cKDTree
T = Transformer.from_crs(4326, 32618, always_xy=True); tx, ty = T.transform(-75.0898, 38.8025)
print("run          hours | tip: max (h)  first flood h22-25  peak h33-40 | shore end max | line elsewhere: max (h), cell-hours > 4 | peak Lewes Brandywine upper_bay")
for n in sys.argv[1:]:
    d = np.load(f"c_{n}.npz"); x, y, z, mk = d["x"], d["y"], d["z_zmin"], d["mask"]; sp = np.where((d["zs"] - z > 1) & (mk > 0), np.hypot(d["u"], d["v"]), 0); h = 18 + np.arange(sp.shape[0])
    tip = np.hypot(x - tx, y - ty) < 1500; f = np.flatnonzero((mk == 2) & (z < 0.5)); k = f[np.argmin(x[f])] if n.startswith("x2") else f[np.argmin(y[f])]; end = np.hypot(x - x[k], y - y[k]) < 700
    dl, _ = cKDTree(np.c_[x[f], y[f]]).query(np.c_[x, y]); line = (dl < 600) & ~tip & ~end & (np.hypot(x - x[k], y - y[k]) > 1500)
    a, b, c = sp[:, tip].max(1), sp[:, end].max(1), sp[:, line].max(1); nm = [str(s) for s in d["pt_names"]]; P = d["pt_zs"].max(0)
    g = lambda v, lo, hi: v[(h >= lo) & (h <= hi)].max() if ((h >= lo) & (h <= hi)).any() else np.nan
    print(f"{n:12s} {h[0]}-{h[-1]} | {a.max():4.1f} ({h[a.argmax()]})  {g(a, 22, 25):4.1f}  {g(a, 33, 40):4.1f} | {b.max():4.1f} | {c.max():4.1f} ({h[c.argmax()]}) {int((sp[:, line] > 4).sum()):6d} | {P[nm.index('Lewes')]:.2f} {P[nm.index('Brandywine')]:.2f} {P[nm.index('upper_bay')]:.2f}")
