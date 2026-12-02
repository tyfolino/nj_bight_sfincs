#!/usr/bin/env python
"""The user's table: channel width at and just below each river source (first 1 km of the
traced path), Sandy peak inflow, today's cell size there, cells across at 25 / 12.5 m."""
from pathlib import Path
import numpy as np, pandas as pd

HERE = Path(__file__).parent
W = Path("/scratch/tpj8/nhdplus_hr/work")
S = pd.read_parquet(W / "samples.parquet")
X = pd.read_csv(HERE / "xsections.csv", dtype={"site": str})
src = pd.read_csv(HERE / "sources_snap.csv", dtype={"site": str})
paths = pd.read_parquet(W / "inflow_paths.parquet", columns=["site", "nhdplusid", "order"])
rows = []
for _, s in src.iterrows():
    ids = paths[(paths.site == s.site) & (paths.order < 40)].nhdplusid.astype("int64")
    sub = S[S.nhdplusid.isin(set(ids)) & S.src_sites.str.contains(s.site)].copy()
    # first 1 km downstream of the source, in path order
    order = dict(zip(ids, paths[(paths.site == s.site) & (paths.order < 40)].order))
    sub["o"] = sub.nhdplusid.map(order)
    sub = sub.sort_values(["o"]).head(80)  # 80 x 12.5 m = 1 km
    xs = X[X.site == s.site]
    wa = sub.w_area.dropna()
    r = {"site": s.site, "river": s.river, "Qpeak_m3s": round(s.qmax, 1),
         "DA_km2": round(s.da_km2_scaled, 0),
         "w_nhd_area": round(wa.median(), 0) if len(wa) >= 0.5 * max(len(sub), 1) else np.nan,
         "w_lidar_edge": (xs.w_wateredge[np.isfinite(xs.w_wateredge)].median()
                          if np.isfinite(xs.w_wateredge).sum() >= 3 else np.nan),
         "w_lidar_range": (f"{xs.w_wateredge.min():.0f}-{xs.w_wateredge.max():.0f}" if len(xs) else ""),
         "w_lidar_bank": xs.w_bank.median() if len(xs) else np.nan,
         "w_curve": round(sub.w_curve.median(), 0) if len(sub) else np.nan,
         "dem": xs.dem.iloc[0] if len(xs) else "",
         "cell_now_m": sub.cell_now.mode().iloc[0] if len(sub) else np.nan,
         "bed_m": round(xs.thalweg_z.median(), 1) if len(xs) else np.nan}
    # the width used: NHD area > lidar water edge (finite) > curve
    if pd.notna(r["w_nhd_area"]):
        w, how = r["w_nhd_area"], "NHD area"
    elif pd.notna(r["w_lidar_edge"]) and r["w_lidar_edge"] < 2.5 * r["w_curve"]:
        w, how = r["w_lidar_edge"], "lidar x-section"
    else:
        w, how = r["w_curve"], "Bieger curve (lidar: pond / flat)"
    r["width_m"], r["method"] = w, how
    r["cells_25m"] = round(w / 25, 1) if pd.notna(w) else np.nan
    r["cells_now"] = round(w / r["cell_now_m"], 2) if pd.notna(w) else np.nan
    rows.append(r)
T = pd.DataFrame(rows).sort_values("width_m")
T.to_csv(HERE / "inflow_widths.csv", index=False)
print(T.to_string(index=False))
