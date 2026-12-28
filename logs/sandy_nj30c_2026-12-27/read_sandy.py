"""Sandy waves off on nj30 with the ocean line moved 3 km at Cape Henlopen, levels interpolated along the line, and Fairmount Dam at flow number 1.2 (nj30c) against nj30, run 3 (nj3r_bed2012c) and 2.x: gauge peaks, the quick tide look, peak level at the marks. Read-only.

    NJ_DOMAIN=nj3r_bed2012c python logs/sandy_nj30c_2026-12-27/read_sandy.py [--without-new]
Gauge peaks = the repo's scorer (gauge_peak_metrics, frozen protocol keys). Marks here are CELL levels (median peak of wet cells
within 100 m), NOT the published pixel score, which needs the ground rasters; use them only run against run.
"""
import re
import subprocess
import sys
from pathlib import Path

import nj_sfincs  # noqa: F401
import netCDF4 as nc
import numpy as np
import pandas as pd
from pyproj import Transformer
from scipy.spatial import cKDTree

sys.path.insert(0, "/cache/home/tpj8/nj_bight_sfincs/logs/mesh_buffer_2026-12-22")
from faces import Faces  # noqa: E402
from nj_sfincs import domain
from nj_sfincs.validate import protocol as p26
from nj_sfincs.validate.core import open_run
from nj_sfincs.validate.metrics import gauge_peak_metrics

R = Path("/cache/home/tpj8/nj_bight_sfincs")
A = "p4-nowaves+river-iv+struct-registry2012"
RUNS = {
    "run3": R / "experiments/nj3r_bed2012c" / A,
    "2.x": R / "experiments/nj2w_bed2012_final/p4-nowaves+river-iv+struct-cohansey-checkvalve+weir-dikes-levees+weir-seabright",
    "nj30": Path("/scratch/tpj8/sandy_nj30_2026-12-26") / A,
    "nj30c": Path("/scratch/tpj8/sandy_nj30c_2026-12-27") / (A + "-fairmount"),
}
if "--without-new" in sys.argv:
    RUNS.pop("nj30c")
NEW = list(RUNS)[-1]
pd.set_option("display.width", 220, "display.max_rows", 99)
rms = lambda e: float(np.sqrt(np.nanmean(np.square(e))))  # noqa: E731

g = p26.gauges()
T = pd.DataFrame(index=g["name"])
for k, d in RUNS.items():
    row = gauge_peak_metrics(open_run(d), d)
    T[k] = [float(row.get(e, np.nan)) for e in g["error_key"]]
DE = "burlington|noaa_cape_may|delaware_city|lewes|marcus|newbold|philadel|reedy|ship_john|bivalve|greenwich|christina|murderkill|sluice"
NY = "battery|bergen|keansburg|south_amboy|arthur|great_kills|narrows|newark"
T["water"] = ["Delaware" if re.search(DE, n) else "NY harbor" if re.search(NY, n) else "NJ coast + bays" for n in T.index]
print("1. SANDY PEAK, model - observed [m], frozen gauge protocol\n" + T.sort_values("water").round(2).to_string())
for n, q in [*T.groupby("water"), ("ALL", T)]:
    print(f"{n:16s} n {q[list(RUNS)].notna().all(axis=1).sum():2d}  " + "  ".join(f"{k}: RMSE {rms(q[k]):.3f} mean {q[k].mean():+.2f}" for k in RUNS))
d = (T[NEW].abs() - T["run3"].abs()).sort_values()
print(f"\nchanged by > 0.05 m against run 3 ({NEW}): better", d[d < -0.05].round(2).to_dict(), "| worse", d[d > 0.05].round(2).to_dict())

print("\n2. TIDE, quick look", flush=True)
print(subprocess.run([sys.executable, "-W", "ignore", str(R / "logs/tide_score_2026-12-26/tide_score.py"), *[f"{k}={v}" for k, v in RUNS.items()]],
                     capture_output=True, text=True, check=True).stdout)

m = p26.marks()
xy = np.c_[Transformer.from_crs(4326, domain.active().epsg, always_xy=True).transform(m["lon"].values, m["lat"].values)]
obs = m[[c for c in m.columns if re.search("obs|elev", c)][0]].astype(float).values
L = pd.DataFrame({"obs": obs}, index=m.iloc[:, 0].astype(str))
for k, p in RUNS.items():
    with nc.Dataset(p / "sfincs_map.nc") as f:
        zs = f["zsmax"]
        pk = np.full(zs.shape[1], -np.inf)
        for i in range(zs.shape[0]):
            v = np.ma.filled(zs[i].astype(float), np.nan)
            pk = np.fmax(pk, np.where(np.abs(v) > 50, np.nan, v))
    F = Faces(p / "sfincs.nc")
    assert len(F.x) == len(pk), (k, len(F.x), len(pk))
    fx, fy = np.asarray(F.x), np.asarray(F.y)
    w = np.flatnonzero(np.isfinite(pk))
    near = cKDTree(np.c_[fx[w], fy[w]]).query_ball_point(xy, 100.0)
    L[k] = [np.median(pk[w[i]]) if len(i) else np.nan for i in near]
print("3. MARKS, peak level of the cells within 100 m (NOT the published score)")
both = L.notna().all(axis=1)
print(f"{both.sum()} of {len(L)} marks have a wet cell in every run; " + "  ".join(f"{k}: none near {int(L[k].isna().sum())}, RMSE {rms((L[k] - L.obs)[both]):.3f} mean {(L[k] - L.obs)[both].mean():+.3f}" for k in RUNS))
c = (L[NEW] - L["run3"]).dropna()
print(f"{NEW} - run3 level: median {c.median():+.3f}, p5 {c.quantile(.05):+.3f}, p95 {c.quantile(.95):+.3f} m; |change| > 0.10 m:")
print(L.loc[c.index[c.abs() > 0.10]].round(2).to_string() if (c.abs() > 0.10).any() else "none")
only = L["run3"].notna() != L[NEW].notna()
print("wet near the mark in only one of the two:", L[only].round(2).to_string() if only.any() else "none")
