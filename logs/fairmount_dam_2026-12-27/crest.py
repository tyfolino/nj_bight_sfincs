"""Fairmount Dam crest from the USGS gauge 150 ft above it (01474500; gauge zero 4.54 ft NAVD88): fit Q = C (H - H0)^1.5; H0 = the level where flow over the dam stops."""
import json, sys
from pathlib import Path
import numpy as np
S = Path(__file__).resolve().parent / "src"; Z0 = 4.54
def iv(n):
    L = [l.split("\t") for l in (S / n).read_text().splitlines() if l and l[0] != "#"]; h = L[0]
    q = next(i for i, c in enumerate(h) if c.endswith("_00060")); s = next(i for i, c in enumerate(h) if c.endswith("_00065")); o = []
    for r in L[2:]:
        try: o.append((float(r[s]), float(r[q])))
        except (ValueError, IndexError): pass
    return np.array(o)
D = {n: iv(n) for n in ("iv_dry.rdb", "iv_sandy.rdb", "iv_wet.rdb")}
for n, d in D.items(): print(n, len(d), "stage", d[:, 0].min(), d[:, 0].max(), "flow", d[:, 1].min(), d[:, 1].max())
a = np.unique(np.vstack(list(D.values())), axis=0)
for lab, lo, hi in (("below 15,000 cfs", 0, 15000), ("below 5,000 cfs", 0, 5000), ("all", 0, 1e9)):
    d = a[(a[:, 1] >= lo) & (a[:, 1] < hi)]; best = min(((lambda C: (np.sqrt(np.mean((np.log(C * (d[:, 0] - h) ** 1.5) - np.log(d[:, 1])) ** 2)), h, C))(np.exp(np.mean(np.log(d[:, 1]) - 1.5 * np.log(d[:, 0] - h)))) for h in np.arange(2, d[:, 0].min() - 0.02, 0.01)))
    print(f"{lab}: H0 = {best[1]:.2f} ft gauge = {best[1] + Z0:.2f} ft = {(best[1] + Z0) * .3048:.2f} m NAVD88; C = {best[2]:.0f} (a 525 ft ogee is ~1,700-2,000; 900 ft ~3,000), log error {best[0]:.3f}, n {len(d)}")
for q in (1000, 2000, 5000, 10000, 20000, 50000):
    i = np.argmin(abs(a[:, 1] - q)); print(q, a[i], f"{(a[i, 0] + Z0) * .3048:.2f} m")
