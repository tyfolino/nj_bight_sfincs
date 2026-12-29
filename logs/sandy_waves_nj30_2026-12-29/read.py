"""False waves by hour (whole run), gauge peaks and the Monmouth marks: waves off, waves on, waves on + rain off. NJ_DOMAIN=nj30_bed2012 python read.py"""
import re, sys; sys.path.insert(0, "logs/wave_engines_2026-12-28")
import nj_sfincs  # noqa: F401
import pandas as pd
from read_cuts import DE, NY, one, rms
R = "experiments/nj30_bed2012/"; N = {"off": "p4-nowaves+river-iv+struct-registry2012", "waves": "p4-premier+river-iv+struct-registry2012", "rainoff": "p4-premier+rain-off+river-iv+struct-registry2012"}
O = {k: one((k, R + v))[1] for k, v in N.items()}
print("1. FALSE WAVES, cells > 11 m, hour: Delaware count (highest there) | elsewhere landward of the forced line")
for k in ("waves", "rainoff"): w = O[k]["w"]; b = {h: v for h, v in w.items() if v[0] + v[2]}; print(f"  {k}:", "CLEAN" if not b else " ".join(f"{h:g}:{v[0]}({v[1]:.0f})|{v[2]}" for h, v in b.items()), "; Delaware highest", round(max(v[1] for v in w.values()), 1), "m; highest anywhere", max((round(v[3], 1), h, v[4], v[5]) for h, v in w.items()))
G = pd.DataFrame({k: o["g"] for k, o in O.items()}); G["water"] = ["Delaware" if re.search(DE, n) else "NY harbor" if re.search(NY, n) else "NJ coast + bays" for n in G.index]; pd.set_option("display.max_rows", 99, "display.width", 200)
print("2. GAUGE PEAKS, model - observed, RMSE (mean), m"); print("\n".join(f"  {n:16s} n {len(q):2d}  " + "  ".join(f"{k} {rms(q[k]):.3f} ({q[k].mean():+.2f})" for k in N) for n, q in [*G.groupby("water"), ("ALL", G)])); print(G.sort_values("water").round(2).to_string())
M = pd.DataFrame({k: o["m"] for k, o in O.items()}).assign(obs=O["off"]["obs"]); print("3. Monmouth marks, cell level within 100 m (not the published score)"); print(M[M.index.str.contains("612[1-4]")].round(2).to_string()); print("4. seconds, total / waves:", {k: o["t"] for k, o in O.items()})
