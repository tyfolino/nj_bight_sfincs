"""Read the cuts by the README's rules. NJ_DOMAIN=nj30_bed2012 python read_cuts.py name=dir ... ; the first name `off` = the waves-off run (gauges and marks only)."""
import re, sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import nj_sfincs  # noqa: F401
import netCDF4 as nc, numpy as np, pandas as pd
from pyproj import Transformer
from scipy.spatial import cKDTree
from nj_sfincs.validate import protocol as p26
from nj_sfincs.validate.core import open_run
from dataclasses import replace
from nj_sfincs import domain
from nj_sfincs.validate import metrics as VM
R = dict(a.split("=", 1) for a in sys.argv[1:]); T0 = np.datetime64("2012-10-28T00:00:00"); rms = lambda e: float(np.sqrt(np.nanmean(np.square(e))))
DE = "burlington|noaa_cape_may|delaware_city|lewes|marcus|newbold|philadel|reedy|ship_john|bivalve|greenwich|christina|murderkill|sluice"; NY = "battery|bergen|keansburg|south_amboy|arthur|great_kills|narrows|newark"
def hrs(v): u = v.units.split("since ")[1].strip().replace(" ", "T")[:19]; return (np.asarray(v[:], "f8") + (np.datetime64(u) - T0) / np.timedelta64(1, "s")) / 3600
def peaks(p):  # one gauge at a time: the scorer raises on a gauge without a single model value before its record ends (possible in a short window)
    dom, act, run, row, miss = domain.active(), VM._domain.active, open_run(p), {}, []
    for q in dom.obs_gauges:
        VM._domain.active = lambda q=q: replace(dom, obs_gauges=(q,))
        try: row.update(VM.gauge_peak_metrics(run, p))
        except ValueError:  # its record stops before the window starts: score the published crest where there is one
            VM._domain.active = lambda q=q: replace(dom, obs_gauges=(replace(q, record_ends=None),)); r = VM.gauge_peak_metrics(run, p); row.update({k: v for k, v in r.items() if "peak_err_pub" in k}); miss.append(q.name)
        finally: VM._domain.active = act
    return row, miss
def one(a):
    n, p = a; p = Path(p); o = {}; g = p26.gauges(); row, o['miss'] = peaks(p); o["g"] = pd.Series([float(row.get(e, np.nan)) for e in g["error_key"]], index=g["name"])
    with nc.Dataset(p / "sfincs.nc") as d: x, y, fl = np.asarray(d["mesh2d_face_x"][:]), np.asarray(d["mesh2d_face_y"][:]), np.asarray(d["mask"][:])
    d = nc.Dataset(p / "sfincs_map.nc"); lon, lat = Transformer.from_crs(32618, 4326, always_xy=True).transform(x, y); de = (lon < -74.6) & (lat > 38.6) & (lat < 39.6); wv = {}
    if "hm0" in d.variables:
        for i, h in enumerate(hrs(d["time"])):
            v = np.ma.filled(d["hm0"][i].astype(float), np.nan).ravel(); v[np.abs(v) > 9e3] = np.nan; b = v > 11; k = int(np.nanargmax(np.where(np.isfinite(v), v, -1))); q = np.where(de & np.isfinite(v), v, -1)
            wv[round(float(h), 1)] = (int((b & de).sum()), float(q.max()), int((b & ~de & (fl > 0)).sum()), float(v[k]), round(float(lon[k]), 2), round(float(lat[k]), 2))
    o["w"] = wv; z = d["zsmax"]; pk = np.full(z.shape[1], -np.inf)
    for i in range(z.shape[0]): v = np.ma.filled(z[i].astype(float), np.nan); pk = np.fmax(pk, np.where(np.abs(v) > 50, np.nan, v))
    m = p26.marks(); xy = np.c_[Transformer.from_crs(4326, 32618, always_xy=True).transform(m["lon"].values, m["lat"].values)]; w = np.flatnonzero(np.isfinite(pk)); near = cKDTree(np.c_[x[w], y[w]]).query_ball_point(xy, 100.0)
    o["m"] = pd.Series([np.median(pk[w[i]]) if len(i) else np.nan for i in near], index=m.iloc[:, 0].astype(str)); o["obs"] = pd.Series(m[[c for c in m.columns if re.search("obs|elev", c)][0]].astype(float).values, index=o["m"].index)
    t = (p / "sfincs.log").read_text(errors="replace"); f = lambda k: (re.search(k + r"\s*:\s*([\d.]+)", t) or [0, "nan"])[1]; o["t"] = (f("Total time"), f("Time in SnapWave")); return n, o
if __name__ == "__main__":
    with ProcessPoolExecutor(min(4, len(R))) as ex: O = dict(ex.map(one, R.items()))
    print("1. FALSE WAVES, cells > 11 m by hour: Delaware count (highest there, m) | elsewhere landward of the forced line; hours with none are left out")
    for n, o in O.items():
        if o["w"]: r = {h: v for h, v in o["w"].items() if h >= 38}; print(f"{n:13s}", "CLEAN" if not any(v[0] + v[2] for v in r.values()) else " ".join(f"{h:g}:{v[0]}({v[1]:.0f})|{v[2]}" for h, v in r.items() if v[0] + v[2]), "; highest anywhere", max((round(v[3], 1), h, v[4], v[5]) for h, v in o["w"].items()))
    print("record stops before the window (scored on the published crest where one exists):", {n: o["miss"] for n, o in O.items()})
    G = pd.DataFrame({n: o["g"] for n, o in O.items()}); G["water"] = ["Delaware" if re.search(DE, n) else "NY harbor" if re.search(NY, n) else "NJ coast + bays" for n in G.index]; pd.set_option("display.width", 220, "display.max_rows", 99); C = list(O)
    print("\n2. GAUGE PEAKS, model - observed (m)"); print("\n".join(f"{n:16s} n {q[C].notna().all(axis=1).sum():2d}  " + "  ".join(f"{k} {rms(q[k]):.3f} ({q[k].mean():+.2f})" for k in C) for n, q in [*G.groupby("water"), ("ALL", G)])); print(G.sort_values("water").round(2).to_string())
    M = pd.DataFrame({n: o["m"] for n, o in O.items()}); ob = O[C[0]]["obs"]; b = M.notna().all(axis=1); print(f"\n3. MARKS, cell level within 100 m, n {b.sum()} (NOT the published score): " + "  ".join(f"{k} {rms((M[k] - ob)[b]):.3f} ({(M[k] - ob)[b].mean():+.3f})" for k in C))
    s = [i for i in M.index if re.search("612[1-4]", i)]; print(M.loc[s].assign(obs=ob[s]).round(2).to_string()); print("\n5. SECONDS, total / wave solver:", {n: o["t"] for n, o in O.items()})
