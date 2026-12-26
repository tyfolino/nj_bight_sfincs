"""Creek tests: tide ratio (fitted M2, model / observed at OBSERVED times, hours 13-38), highest level, J10 (hours 3-6). Finished runs only. Read-only."""
import warnings
from pathlib import Path
import netCDF4 as nc, numpy as np, pandas as pd
from nj_sfincs import domain
from nj_sfincs.validate.metrics import _obs_series
warnings.filterwarnings("ignore")
G = Path("/scratch/tpj8/engine_gate"); S = G / "creek_mesh_2026-12-23"
D = {"run3": Path("/cache/home/tpj8/nj_bight_sfincs/experiments/nj3r_bed2012c/p4-nowaves+river-iv+struct-registry2012"), "frozen_f1": S / "frozen_nvf1", "creek_f100": S / "creek_f100", "creek_f1": S / "creek_f1",
     "slope_f100": G / "river_test_2026-12-22/river_slope", "slope_f1": S / "slope_nvf1"}
t0, R = np.datetime64("2012-10-28"), {}
for k, d in D.items():
    if not (d / "sfincs.log").exists() or "Simulation finished" not in (d / "sfincs.log").read_text(errors="replace"): print("not finished, skipped:", k); continue
    f = nc.Dataset(d / "sfincs_his.nc"); n = [b"".join(np.ma.filled(r, b" ")).decode().strip() for r in f["station_name"][:]]
    h = (np.asarray(nc.num2date(f["time"][:], f["time"].units, only_use_cftime_datetimes=False), "datetime64[s]") - t0) / np.timedelta64(1, "h")
    z = np.ma.filled(f["point_zs"][:].astype(float), np.nan); z[abs(z) > 50] = np.nan; R[k] = (h, dict(zip(n, z.T)))
def m2(h, v):
    w, x = 2 * np.pi / 12.4206, h - h.mean(); c = np.linalg.lstsq(np.c_[np.ones_like(x), x, np.cos(w * h), np.sin(w * h)], v, rcond=None)[0]; return 2 * np.hypot(c[2], c[3])
obs, rows = {g.name: g for g in domain.active().obs_gauges}, []
for g in R["run3"][1]:
    r = {"gauge": g.replace("usgs_tidal_", "").replace("noaa_", "")}; oh = None
    try:
        o = _obs_series(obs[g]); oh = (np.asarray(o[0], "datetime64[s]") - t0) / np.timedelta64(1, "h"); ov = np.asarray(o[1], float); ok = np.isfinite(ov) & (oh >= 13) & (oh <= 38); oh, ov = oh[ok], ov[ok]
        if len(oh) < 40 or np.ptp(oh) < 12.4: oh = None
        else: r["obs_M2"], r["obs_max"] = m2(oh, ov), ov.max()
    except Exception: oh = None
    for k, (h, q) in R.items():
        if g not in q or not np.isfinite(q[g]).all(): continue
        r["J_" + k] = np.std(np.diff(np.interp(np.arange(3, 6.001, 1 / 6), h, q[g]), 2))
        if oh is not None: v = np.interp(oh, h, q[g]); r["R_" + k], r["dmax_" + k] = m2(oh, v) / r["obs_M2"], v.max() - r["obs_max"]
    rows.append(r)
T = pd.DataFrame(rows).set_index("gauge"); pd.set_option("display.width", 250); pd.set_option("display.max_rows", 99)
for p, lab in (("R_", "M2 range, model / observed"), ("dmax_", "highest level, model - observed [m] (hours 13-38)")):
    c = [x for x in T if x.startswith(p)]; print("\n" + lab); print(T.dropna(subset=[p + "run3"])[(["obs_M2"] if p == "R_" else []) + c].rename(columns=lambda x: x.replace(p, "")).round(2).to_string())
    print("mean abs miss:", (T[c] - (1 if p == "R_" else 0)).abs().mean().round(3).to_dict())
c = [x for x in T if x.startswith("J_")]; print("\nJ10 hours 3-6: sum", T[c].sum().round(2).to_dict(), "| gauges > 0.05 m", (T[c] > .05).sum().to_dict()); print(T[c][(T[c] > .03).any(axis=1)].round(3).to_string())
