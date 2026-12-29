"""Three checks behind the choice: is newflux's null twin a different run; how high do its waves get in the Delaware; which marks move. python check_choice.py"""
import sys; sys.path.insert(0, "logs/wave_engines_2026-12-28")
import nj_sfincs  # noqa: F401
import netCDF4 as nc, numpy as np
from read_cuts import one
G = "/scratch/tpj8/engine_gate/wave_engines_2026-12-28/cuts/"; O = {k: one((k, G + k))[1] for k in ("newflux", "newflux_null", "ours_trim", "ours_null")}
A, B = (nc.Dataset(G + k + "/sfincs_map.nc") for k in ("newflux", "newflux_null"))
for v in ("zs", "hm0"):
    a, b = (np.ma.filled(d[v][-6].astype(float), np.nan).ravel() for d in (A, B)); e = np.abs(a - b); e = e[np.isfinite(e) & (e < 100)]; print(v, "newflux vs null, one hour: same", round(100 * float((e == 0).mean()), 1), "% p99.9", float(np.percentile(e, 99.9)), "max", float(e.max()))
for k, o in O.items(): print(k, "highest wave in the Delaware by hour:", {h: round(v[1], 1) for h, v in o["w"].items() if v[1] > 7})
ob = O["newflux"]["obs"]; f, t = O["newflux"]["m"] - ob, O["ours_trim"]["m"] - ob; k = f.notna() & t.notna(); r = lambda e: round(float(np.sqrt((e ** 2).mean())), 3)
for n, q in (("all", k), ("without 6121-6124", k & ~f.index.str.contains("612[1-4]"))): print("marks", n, int(q.sum()), "newflux", r(f[q]), "ours_trim", r(t[q]))
rng = np.random.default_rng(0); i = np.flatnonzero(k); d = [np.sqrt((f.values[j] ** 2).mean()) - np.sqrt((t.values[j] ** 2).mean()) for j in (rng.choice(i, i.size) for _ in range(5000))]; print("paired RMSE change newflux - ours_trim", np.round(np.percentile(d, [2.5, 50, 97.5]), 3))
g = O["newflux"]["g"].abs() - O["ours_trim"]["g"].abs(); print("gauges: newflux better by >2 cm", int((g < -.02).sum()), "worse", int((g > .02).sum()), "of", int(g.notna().sum()))
