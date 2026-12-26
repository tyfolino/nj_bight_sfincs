"""nj3r build on the RULE bed: frame + face z + the REAL mask/boundary code + the rule SnapWave staircase.

2026-12-20 (Step 2) copy of the 12-19 build (logs/grid_rules_2026-12-19/nj3r_build), on the registered nj3r domain
(nj_sfincs/domain.py NJ3R) and the refreshed data/nj3r_design/:
  * refinement gate = the per-cell minimum of the two rule beds (2012-10-29, 2026-12-31) at 25 m, each min-pooled
    from 3.125 m (scripts/build_bed_rules.py --stage bed25 --date lower → bed25_min_lower.tif);
  * face z = that bed, then GMRT v4 where it has no data (the 0.4 % of the frame outside the bed's frame).
Then model.apply_mask_and_boundary (the edge rule, the 500 m inflow walls, the arm whitelist, the invariants; an
invariant failure is printed, not fatal, so the report still runs), and the SnapWave mask built exactly as
model.add_waves does for WaveConfig.snapwave_domain = "rule".

Writes to /scratch/tpj8/grid_rules_2026-12-20_rulebed/nj3r_build/ (outside experiments/; never the sweep driver) and
out/frame_mask_nj3r.{txt,npz,png} beside this script.
"""

import os
import shutil
import sys
import time
import traceback
from pathlib import Path

os.environ.setdefault("NJ_DOMAIN", "nj3r")
import nj_sfincs  # noqa: F401  (pyproj before hydromt_sfincs)

import geopandas as gpd
import numpy as np
from hydromt_sfincs import SfincsModel
from scipy.spatial import cKDTree

from nj_sfincs import domain as D
from nj_sfincs import model
from nj_sfincs import snapwave_domain as sd
from nj_sfincs.config import BaseConfig

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
OUT = HERE / "out"
OUT.mkdir(exist_ok=True)
SCR = Path("/scratch/tpj8/grid_rules_2026-12-20_rulebed")
GATE = Path("/scratch/tpj8/nj_bight_sfincs_data/bed_rules_nj3r/bed25/bed25_min_lower.tif")
GMRT = ROOT / "data/elevation_v4/gmrt_v4.tif"
LOG = open(OUT / "frame_mask_nj3r.txt", "w")


def say(*a):
    s = " ".join(str(x) for x in a)
    print(s, flush=True)
    LOG.write(s + "\n")
    LOG.flush()


dom = D.active()
assert dom.name == "nj3r", dom.name
base = BaseConfig()
SMOKE = os.environ.get("SMOKE") == "1"  # a 30 km box at Barnegat Inlet, refinement <= 100 m: tests the script in minutes
work = SCR / ("nj3r_build_smoke" if SMOKE else "nj3r_build")
if SMOKE:
    OUT = HERE / "out_smoke"
    OUT.mkdir(exist_ok=True)
    LOG = open(OUT / "frame_mask_nj3r.txt", "w")
shutil.rmtree(work, ignore_errors=True)
work.mkdir(parents=True)
t0 = time.time()

# 1. frame (region ∪ wave band) + refinement, as build_static ------------------------------------------------------
sf = SfincsModel(data_libs=base.data_libs, root=str(work), mode="w+")
frame = model.frame_region_file(base.region, dom.frame_regions, work)
ref = gpd.read_file(base.refinement)
if SMOKE:
    import shapely

    box = shapely.box(-74.25, 39.62, -73.9, 39.85)
    frame = work / "smoke_box.geojson"
    gpd.GeoDataFrame(geometry=[box], crs=4326).to_file(frame)
    _b = gpd.GeoSeries([box], crs=4326).to_crs(ref.crs).iloc[0]
    ref = ref[ref.intersects(_b) & (ref.refinement_level <= 2)]
say(f"domain {dom.name}; refinement rows {len(ref):,}; frame polygon {frame}")
model.create_quadtree_frame(
    sf, region={"geom": str(frame)}, res=base.base_res, rotated=base.rotated, crs=base.crs,
    refinement_polygons=ref, elevation_list=[{"elevation": str(GATE)}], pad_cells=dom.frame_pad_cells)
g = sf.quadtree_grid.data
at = model._grid_attrs(sf)
say(f"grid built in {(time.time() - t0) / 60:.0f} min; faces {g.grid.n_face:,}; frame x0 {at['x0']:.0f} y0 "
    f"{at['y0']:.0f} rotation {at['rotation']:.3f}")

# 2. face z --------------------------------------------------------------------------------------------------------
t1 = time.time()
sf.quadtree_elevation.create(elevation_list=[{"elevation": str(GATE)}, {"elevation": str(GMRT)}],
                             buffer_cells=0, nrmax=2000)
z = sf.quadtree_grid.data["z"].values
say(f"face z in {(time.time() - t1) / 60:.0f} min; NaN faces {int(np.isnan(z).sum()):,}")

# 3. the real mask + boundary code ---------------------------------------------------------------------------------
t1 = time.time()
inv = "PASS"
try:
    model.apply_mask_and_boundary(base, sf)
except Exception as e:  # report, don't die: the invariant list IS a result here
    inv = f"FAILED: {type(e).__name__}"
    say("=" * 100 + "\n" + "".join(traceback.format_exception(e))[-6000:] + "=" * 100)
try:
    sf.quadtree_grid.write()  # sfincs.nc in the work dir: the grid survives a bug in the report below
except Exception as e:
    say(f"(grid not written: {e})")
g = sf.quadtree_grid.data
mask = g["mask"].values
lev = g["level"].values
z = g["z"].values
fx, fy = model._face_xy(sf)
say(f"\nmask in {(time.time() - t1) / 60:.1f} min; invariants {inv}")
say(f"faces {len(mask):,}: inactive {int((mask == 0).sum()):,}  active {int((mask == 1).sum()):,}  forced "
    f"{int((mask == 2).sum()):,}  outflow {int((mask == 3).sum()):,}")
res = {1: "200 m", 2: "100 m", 3: "50 m", 4: "25 m", 5: "12.5 m"}
say("by level (all / computed): " + "   ".join(
    f"{res[k]} {int((lev == k).sum()):,} / {int(((lev == k) & (mask > 0)).sum()):,}" for k in sorted(res)))
nan_act = (mask > 0) & np.isnan(z)
say(f"computed faces with no bed (Step 2 covers): {int(nan_act.sum()):,}")
if (mask == 3).any():
    zo = z[mask == 3]
    say(f"open edge faces: bed p5/p50/p95 {np.nanpercentile(zo, [5, 50, 95]).round(1)} m")
for a in dom.boundary_arms:
    n = int((a.contains(fx, fy) & (mask == 2)).sum())
    flag = "" if a.min_cells <= n <= a.max_cells else f"   ⚠️ outside nj2's bracket [{a.min_cells}, {a.max_cells}]"
    say(f"  arm {a.name:20s} {n:5d} forced faces{flag}")

# 4. inflows on computed faces -------------------------------------------------------------------------------------
src = sf.data_catalog.get_geodataset(dom.discharge_geodataset).vector.to_gdf().to_crs(sf.crs)
act = np.flatnonzero(mask > 0)
d_act, _ = cKDTree(np.c_[fx[act], fy[act]]).query(np.c_[src.geometry.x, src.geometry.y])
d_any, i_any = cKDTree(np.c_[fx, fy]).query(np.c_[src.geometry.x, src.geometry.y])
on_inactive = mask[i_any] == 0
say(f"\ninflows {len(src)}: on an inactive face {int(on_inactive.sum())}; distance to the nearest computed face "
    f"p50 {np.median(d_act):.0f} m, max {d_act.max():.0f} m (staging moves a source <= 300 m)")
for k in np.argsort(-d_act)[:5]:
    say(f"   {src.index[k]}  {d_act[k]:.0f} m  (nearest face mask {mask[i_any[k]]})")

# 5. SnapWave, as model.add_waves for snapwave_domain = "rule" -----------------------------------------------------
sea = sd.band_faces(dom, sf.crs, fx, fy, z) & (mask == 0)
steps = sd.steps_from_band(g["n"].values, g["m"].values, lev, sea,
                           strip_rows=max(1, round(dom.snapwave_strip_m / base.base_res)))
sea = sd.sea_inside_staircase(g["n"].values, g["m"].values, lev, z, mask, steps, sea,
                              g.grid.face_face_connectivity)  # 12-20: the band places the edge only
_s, footprint = sd.domain_cell_sets(dom, sf.crs, fx, fy, z)
swm, info = sd.build_snapwave_mask(g["n"].values, g["m"].values, lev, z, mask, steps, -np.inf, sea=sea,
                                   footprint=footprint)
say(f"\nSnapWave rule staircase: {len(steps.steps)} steps, rows {steps.n_bottom}..{steps.n_top}, m_west {steps.m_west}")
n1, m1 = sd.level1_index(g["n"].values, g["m"].values, lev)
for lo, hi, M in steps.steps:
    e = (swm == 2) & (n1 >= lo) & (n1 <= hi) & (m1 == M)
    ze = z[e]
    say(f"   rows {lo:4d}-{hi:4d}  column {M:4d}  east-edge forced faces {int(e.sum()):4d}  bed "
        + (f"{np.nanmin(ze):6.1f} .. {np.nanmax(ze):6.1f} (p50 {np.nanmedian(ze):6.1f}) m" if e.any() else "-"))
say(f"SnapWave: active {info['n_active']:,} (band {info['n_band']:,}); forced {info['n_boundary']:,} at "
    f"{info['boundary_z_max']:.1f} .. {info['boundary_z_min']:.1f} m; computed faces without waves "
    f"{info['n_sfincs_without_waves']:,}; computed faces seaward of the edge {info['n_sfincs_outside_band']} "
    f"(must be 0); edge faces left unforced (shallower than {sd.BND_ZMAX} m) {info['n_edge_too_shallow']}")
pl = sd.boundary_polyline(steps, at)

np.savez_compressed(OUT / "frame_mask_nj3r.npz", x=fx, y=fy, level=lev, mask=mask, z=z, swm=swm,
                    n1=n1, m1=m1, poly=pl, steps=np.array(steps.steps), attrs=np.array([at[k] for k in
                    ("x0", "y0", "dx", "dy", "rotation")]))

# 6. map -----------------------------------------------------------------------------------------------------------
import matplotlib  # noqa: E402

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

fig, ax = plt.subplots(figsize=(11, 14))
s = slice(None, None, 7)
ax.scatter(fx[swm > 0][s], fy[swm > 0][s], s=0.2, c="#9ecae1", lw=0, label="SnapWave active")
ax.scatter(fx[(mask == 1)][s], fy[(mask == 1)][s], s=0.2, c="#cccccc", lw=0, label="computed")
for code, col, lab in ((2, "#d62728", "forced water level"), (3, "#2ca02c", "open edge (drains)")):
    ax.scatter(fx[mask == code], fy[mask == code], s=1.5, c=col, lw=0, label=lab)
ax.scatter(fx[swm == 2], fy[swm == 2], s=1.5, c="#1f77b4", lw=0, label="SnapWave forced edge")
ax.plot(pl[:, 0], pl[:, 1], "-", c="#1f77b4", lw=0.6)
ax.scatter(src.geometry.x, src.geometry.y, marker="^", s=18, c="k", label=f"{len(src)} inflows")
ax.set_aspect("equal")
ax.legend(loc="lower right", markerscale=6, fontsize=8)
ax.set_title(f"nj3r frame + mask (scratch build): {len(mask):,} faces, {int((mask > 0).sum()):,} computed")
fig.savefig(OUT / "frame_mask_nj3r.png", dpi=130, bbox_inches="tight")
say(f"\nwrote {OUT}/frame_mask_nj3r.{{txt,npz,png}}; total {(time.time() - t0) / 60:.0f} min")
sys.exit(0)
