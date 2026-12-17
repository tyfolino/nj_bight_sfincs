"""Approximate p26 HWM residuals of an UNSCORED run: the premier's scored residual (res_B of the niter400 pair CSV — in pair_X_vs_v210 CSVs res_A = X, res_B = v210, d = A − B;
p26 = median of wet pixels, 50 m) + the run − premier Δ of FACE zsmax (median over wet faces with centres within
100 m of the mark). A proxy, not the scored estimator; checked on the 4 scored null copies. Read-only, light.
    python approx_hwm.py <edges.npz> <premier dir> <test dir> <null dir> [...]"""
import sys
from pathlib import Path

import netCDF4 as nc
import numpy as np
import pandas as pd
import pyproj
from scipy.spatial import cKDTree

R = Path(__file__).resolve().parents[1]
z = np.load(sys.argv[1])
cx, cy = z["cx"], z["cy"]
P, T, nulls = sys.argv[2], sys.argv[3], sys.argv[4:]
A = pd.read_csv(R / "snapwave_niter400_read_2026-12-14/pair_niter400_vs_v210_marks.csv", dtype={"hwm_id": str})
A["res_P"] = A.res_B  # the 2.1.0 premier (v210)
NC = {"1.2501": R / "paper_read_2026-12-01/pair_null2501_vs_v210_marks.csv",
      "1.2499": R / "snapwave_niter400_read_2026-12-14/pair_null12499_vs_v210_marks.csv",
      "1.2502": R / "snapwave_niter400_read_2026-12-14/pair_null12502_vs_v210_marks.csv",
      "1.2498": R / "snapwave_niter400_read_2026-12-14/pair_null12498_vs_v210_marks.csv"}
mx, my = pyproj.Transformer.from_crs(4326, 32618, always_xy=True).transform(A.lon.values, A.lat.values)
tree = cKDTree(np.c_[cx, cy])
near = tree.query_ball_point(np.c_[mx, my], 100.0)


def zmax(r):
    d = nc.Dataset(r + "/sfincs_map.nc")
    d.set_auto_mask(False)
    zs = d["zsmax"][:].max(0) if d["zsmax"].ndim == 2 else d["zsmax"][:]
    zb = d["zb"][:]
    zs = np.where((np.abs(zs) < 1e3) & (zs > zb + 0.01), zs, np.nan)
    return np.array([np.nanmedian(zs[i]) if len(i) and np.isfinite(zs[i]).any() else np.nan for i in near])


z0 = zmax(P)
def rms(e):
    return float(np.sqrt(np.nanmean(e**2)))

ok = np.isfinite(z0)
print(f"marks {len(A)}; with a wet face within 100 m in the premier {ok.sum()}")
print(f"premier scored (p26 median-50 m) RMSE {rms(A.res_P[ok]):.3f} bias {np.nanmean(A.res_P[ok]):+.3f}")
for (k, f), r in zip(NC.items(), nulls):
    s = pd.read_csv(f, dtype={"hwm_id": str}).set_index("hwm_id").reindex(A.hwm_id)
    a = A.res_P.values + (zmax(r) - z0)
    print(f"null {k}: approx RMSE {rms(a[ok]):.3f} bias {np.nanmean(a[ok]):+.3f} | scored RMSE {rms(s.res_A.values[ok]):.3f} "
          f"bias {np.nanmean(s.res_A.values[ok]):+.3f} | per-mark |approx−scored| p90 {np.nanpercentile(np.abs(a - s.res_A.values)[ok], 90):.3f}")
d = zmax(T) - z0
a = A.res_P.values + d
print(f"TEST approx RMSE {rms(a[ok]):.3f} bias {np.nanmean(a[ok]):+.3f}")
A["d_test"] = d
print("\nby basin: n, mean face-zsmax Δ (test − premier), max |Δ|")
g = A[ok].groupby("basin").d_test.agg(["count", "mean", lambda x: x.abs().max()])
print(g.sort_values("mean").round(3).to_string())
print("\nmarks with |Δ| > 0.05 m: id, basin, premier residual (scored) → approx")
for _, r in A[ok & (np.abs(d) > 0.05)].sort_values("d_test").iterrows():
    print(f"  {r.hwm_id:6s} {r.basin:20s} {r.res_P:+.3f} → {r.res_P + r.d_test:+.3f}  (Δ {r.d_test:+.3f})")
