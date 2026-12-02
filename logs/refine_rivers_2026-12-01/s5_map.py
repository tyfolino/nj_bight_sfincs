#!/usr/bin/env python
"""Overview PNG: the ring, the selected channels (variant A12+6 and B12 extras), the 61 sources;
inset: Vincentown, today's mesh cells + the candidate 12.5 / 6.25 m polygons."""
from pathlib import Path
import geopandas as gpd, numpy as np, pandas as pd, matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.collections import PolyCollection
import xarray as xr

HERE = Path(__file__).parent; ROOT = HERE.parents[1]
ring = gpd.read_file(ROOT / "data/region_nj2.geojson").to_crs(32618)
A = gpd.read_file(HERE / "refine_rivers_A12p6.geojson").to_crs(32618)
B = gpd.read_file(HERE / "refine_rivers_B12.geojson").to_crs(32618)
src = pd.read_csv(HERE / "sources_snap.csv", dtype={"site": str})
sg = gpd.GeoDataFrame(src, geometry=gpd.points_from_xy(src.lon, src.lat), crs=4326).to_crs(32618)

fig = plt.figure(figsize=(13, 10))
ax = fig.add_axes([0.03, 0.05, 0.55, 0.9])
ring.boundary.plot(ax=ax, color="0.6", lw=0.5)
B.plot(ax=ax, facecolor="#9ecae1", edgecolor="#9ecae1", lw=0.8)
A[A.refinement_level == 4].plot(ax=ax, facecolor="#08519c", edgecolor="#08519c", lw=1.4)
A[A.refinement_level == 5].plot(ax=ax, facecolor="#e6550d", edgecolor="#e6550d", lw=0.8)
sg.plot(ax=ax, color="k", markersize=8)
ax.set_title("Candidate river refinement on nj2\nblue = inflow channels 12.5 m, orange = 6.25 m, "
             "light blue = + creeks draining >= 10 km2 (B12)", fontsize=9)
ax.set_xticks([]); ax.set_yticks([]); ax.set_aspect("equal")
# Vincentown inset
x0, y0 = sg[sg.site == "01465850"].geometry.iloc[0].coords[0]
win = (x0 - 1500, x0 + 1500, y0 - 1200, y0 + 1800)
ax.add_patch(plt.Rectangle((win[0], win[2]), win[1] - win[0], win[3] - win[2], fill=False, color="r"))
ds = xr.open_dataset(ROOT / "data/frozen_mesh_nj2/sfincs.nc")
fx, fy, lev = ds.mesh2d_face_x.values, ds.mesh2d_face_y.values, ds.level.values
rot = np.deg2rad(ds.attrs["rotation"]); dx = ds.attrs["dx"]
m = (fx > win[0] - 300) & (fx < win[1] + 300) & (fy > win[2] - 300) & (fy < win[3] + 300)
c, s = np.cos(rot), np.sin(rot)
polys = []
for x, y, L in zip(fx[m], fy[m], lev[m]):
    h = dx / 2 ** (L - 1) / 2
    loc = np.array([[-h, -h], [h, -h], [h, h], [-h, h]])
    polys.append(np.c_[x + c * loc[:, 0] - s * loc[:, 1], y + s * loc[:, 0] + c * loc[:, 1]])
ax2 = fig.add_axes([0.6, 0.3, 0.38, 0.6])
ax2.add_collection(PolyCollection(polys, facecolor="none", edgecolor="0.5", lw=0.3))
A[A.refinement_level == 4].plot(ax=ax2, color="#08519c", alpha=0.45, lw=0)
A[A.refinement_level == 5].plot(ax=ax2, color="#e6550d", alpha=0.6, lw=0)
fl = gpd.read_parquet("/scratch/tpj8/nhdplus_hr/work/flowlines_nj2.parquet")
fl.cx[win[0]:win[1], win[2]:win[3]].plot(ax=ax2, color="k", lw=0.6)
sg.plot(ax=ax2, color="r", markersize=25)
ax2.set_xlim(win[0], win[1]); ax2.set_ylim(win[2], win[3]); ax2.set_aspect("equal")
ax2.set_xticks([]); ax2.set_yticks([])
ax2.set_title("S Br Rancocas at Vincentown (3 km): today's cells (grey),\nNHDPlus HR lines (black), "
              "12.5 m band (blue), 6.25 m band (orange), source (red)", fontsize=9)
fig.text(0.6, 0.2, "Hydrography: USGS NHDPlus HR (public domain).\nBankfull widths: Bieger et al. 2015, JAWRA 51(3).",
         fontsize=8)
fig.savefig(HERE / "overview.png", dpi=130)
print("ok")
