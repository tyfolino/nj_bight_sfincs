"""Step 1d: the RULE refinement recipe for the rule-built Model 3.0 grid -> out/refinement_rules.geojson.

Rules (cell size by bed height and public maps; bed gates are hydromt's: a cell is split where the bed at its four
corners overlaps [zmin, zmax]):
  100 m   every computed cell with bed below +10 m                                  (r1_below_10m)
   50 m   bed below +3 m; and every NHD river / canal area (StreamRiver, CanalDitch) (r2_below_3m, r2_nhd_rivers)
   25 m   bed -8..+3 m within 6 km of the forced sea line (surf zone, inlets, barrier islands, back-bay margins)
          developed land (NLCD 2012 or 2025, classes 21-24) with bed -1..+5 m          (r3_built_low)
          NHD channels narrower than 50 m, bed below +3 m                              (narrow_channels_*, rivers/)
 12.5 m   every inflow channel, gauge to open water, narrower than 25 m, bed >= -4.5 m  (river_4_*, rivers/)
Everything else 200 m. Large rule polygons are cut into 10 km tiles: hydromt builds one shapely square per cell in a
polygon's bounding box, so tiling only bounds the run time; the union is unchanged. MultiPolygons are exploded
(hydromt reads .exterior and crashes on them; holes are honoured).

    python build_refinement_rules.py [--dev-buffer-m 100] [--out FILE]

``--dev-buffer-m B --dev-buffer-z LO HI`` (default 100 m, -20..+1 m since 2026-12-22, user; logs/mesh_buffer_2026-12-22/): a 25 m
row family (r3_built_low_buffer), everything computed within B m of a developed-land patch, water included, so the 25 / 50 m
jump does not sit on the bulkhead. hydromt splits a cell when ANY of its bed range is in the gate, so HI is a plain gate but
water deeper than LO (and 50 m round it) is cut out of the polygon: small cells there shorten the whole model's time step.
The job tested ``--surf raw --dev-buffer-m 100 --dev-buffer-z -100 5``; the frozen 12-20 mesh is ``--surf raw --dev-buffer-m 0``.

``--surf smooth`` (default since 2026-12-22, user; logs/surf_zone_2026-12-22/): the surf row is 25 m from the shore out to
the -8 m contour of the SMOOTHED gate bed (Gaussian, sigma 400 m, as the wavemaker line), the part joined to ground above
+0.5 m, whatever the depth of troughs inside. ``--surf raw`` = the row that made the frozen 12-20 mesh (bed -8..+3 m, cell
by cell: it copies ridges, shoals and channels); with ``--dev-buffer-m 0`` it gives data/nj3r_design/refinement_nj3r.geojson.
"""
from __future__ import annotations

import argparse
from pathlib import Path

_ap = argparse.ArgumentParser(description="rule refinement polygons (Table S3)")
_ap.add_argument("--dev-buffer-m", type=float, default=100.0, help="buffer around the developed-land patches [m]")
_ap.add_argument("--dev-buffer-z", type=float, nargs=2, default=(-20.0, 1.0), metavar=("LO", "HI"), help="its bed range [m]")
_ap.add_argument("--out", type=Path, default=None, help="output GeoJSON (default out/refinement_rules.geojson)")
_ap.add_argument("--surf", choices=("smooth", "raw"), default="smooth", help="the 25 m surf-zone row")
ARGS = _ap.parse_args()

import nj_sfincs  # noqa: F401
import geopandas as gpd
import numpy as np
import pandas as pd
import pyproj
import rasterio
import shapely
from rasterio.enums import Resampling
from rasterio.features import rasterize, shapes
from rasterio.vrt import WarpedVRT
from shapely.geometry import LineString, box, shape

from nj_sfincs import domain as D

import sys  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "step1"))
from forced_line_nj3 import nj3_domain  # noqa: E402

NJ3L = nj3_domain()  # D.NJ3 with the 3.0 forced line

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
OUT = HERE / "out"
OUT.mkdir(exist_ok=True)
SCR = Path("/scratch/tpj8/grid_rules_2026-12-20_rulebed")
CRS, RES, TILE = 32618, 25.0, 10_000.0
SURF_KM = 6.0
UNGATED = 99999.0
COLUMNS = ["name", "refinement_level", "zmin", "zmax", "why", "geometry"]
tf = pyproj.Transformer.from_crs(4326, CRS, always_xy=True)

dom = gpd.read_file(ROOT / "logs/grid_rules_2026-12-20_rulebed/step1/out_c/active_c.geojson").to_crs(CRS).union_all()
x0, y0, x1, y1 = dom.bounds
tiles = [box(x, y, x + TILE, y + TILE) for x in np.arange(x0, x1, TILE) for y in np.arange(y0, y1, TILE)]


def tiled(geom, name, lev, z0, z1, why):
    rows = []
    for i, t in enumerate(tiles):
        g = geom.intersection(t)
        if g.is_empty:
            continue
        for j, p in enumerate(getattr(g, "geoms", [g])):
            if p.geom_type == "Polygon" and p.area > 1.0:
                rows.append(dict(name=f"{name}_{i}_{j}", refinement_level=lev, zmin=z0, zmax=z1, why=why, geometry=p))
    return rows


rows = []
rows += tiled(dom, "r1_below_10m", 1, -100.0, 10.0, "100 m below +10 m")
rows += tiled(dom, "r2_below_3m", 2, -100.0, 3.0, "50 m below +3 m")

fl = LineString([tf.transform(lo, la) for _n, lo, la in D.read_waterlevel_line(NJ3L.waterlevel_line)])
surf = dom.intersection(fl.buffer(SURF_KM * 1e3))
AT = len(rows)  # the surf row's place in the list
if ARGS.surf == "raw":
    rows += tiled(surf, "r3_surf_dune", 3, -8.0, 3.0, f"25 m on bed -8..+3 m within {SURF_KM:.0f} km of the forced sea line")

# ── the 25 m raster of step 1 (mask + min-of-both-beds) for the gate PRE-FILTERS ───────────────────────────────
# hydromt re-sorts all cells on every refine call (~0.5-1 s at 5 M cells), so 31,000 developed-land pieces would take
# hours. The pre-filters keep a SUPERSET of where hydromt's own gate can pass (50 m blocks of the 25 m min bed,
# grown one block), merge pieces closer than 50 m and drop slivers under one 50 m cell; hydromt applies the gate.
c = np.load(SCR / "c_domain.npz")
m = c["m"]
T = rasterio.Affine(*c["T"])
H, W = (int(v) for v in c["shape"])
d0 = np.load(SCR / "flood_fill_arrays_dilate.npz")
T0 = rasterio.Affine(*d0["T"])
H0, W0 = d0["shape"]
ro, co = int(round((T.f - T0.f) / RES)), int(round((T0.c - T.c) / RES))
zf = np.full((H, W), 99.0, "float32")
zf[ro:ro + H0, co:co + W0] = d0["zf"]
from scipy import ndimage  # noqa: E402

zlo = ndimage.minimum_filter(zf, size=6)  # 150 m window: a 50 m parent grown one block each way
zhi = ndimage.maximum_filter(np.where(zf > 90, -99.0, zf), size=6)


def clean(mask, min_px=4):
    mask = ndimage.binary_closing(mask, iterations=2) | mask
    lab, n = ndimage.label(mask)
    sz = ndimage.sum(mask, lab, range(1, n + 1))
    return np.isin(lab, np.where(sz >= min_px)[0] + 1)


def polys(mask, min_px=4, cut=None):
    mask = clean(mask, min_px)
    if cut is not None:
        mask &= ~cut
    gs = [shape(g).simplify(RES / 2) for g, v in shapes(mask.astype("uint8"), mask=mask, transform=T) if v == 1]
    return shapely.make_valid(shapely.union_all(gs)) if gs else shapely.Polygon()


if ARGS.surf == "smooth":
    near = rasterize([(surf, 1)], out_shape=(H, W), transform=T, dtype="uint8").astype(bool) & m
    jj, ii = np.where(near.any(0))[0], np.where(near.any(1))[0]
    w = np.s_[max(ii[0] - 80, 0):ii[-1] + 81, max(jj[0] - 80, 0):jj[-1] + 81]  # the band + 5 sigma
    has = zf[w] < 90
    sig = 400.0 / RES
    zs = ndimage.gaussian_filter(np.where(has, zf[w], 0), sig) / np.maximum(ndimage.gaussian_filter(has.astype("f4"), sig), 1e-3)
    band = near[w] & has & (zs >= -8.0)
    lab, _ = ndimage.label(band, structure=np.ones((3, 3), bool))
    keep = np.unique(lab[band & (zf[w] > 0.5)])
    bandm = np.zeros((H, W), bool)
    bandm[w] = np.isin(lab, keep[keep > 0])
    gs = [shape(g) for g, v in shapes(bandm.astype("uint8"), mask=bandm, transform=T) if v == 1]
    rows[AT:AT] = tiled(shapely.make_valid(shapely.union_all(gs)), "r3_surf_dune", 3, -100.0, 3.0,
                        f"25 m from the shore to the -8 m contour of the smoothed bed (sigma 400 m), within {SURF_KM:.0f} km of the forced sea line")
    print(f"surf band {bandm.sum() * RES * RES / 1e6:.1f} km2 in {len(gs)} pieces", flush=True)

riv = []
for h in ("0203", "0204"):
    a = gpd.read_file(SCR / f"dl/nhdplushr/{h}/NHDPLUS_H_{h}_HU4_GDB.gdb", layer="NHDArea", columns=["FType"])
    riv.append(a[a.FType.isin([460, 336])].to_crs(CRS))
rivm = rasterize([(gm, 1) for gm in pd.concat(riv).geometry], out_shape=(H, W), transform=T, fill=0,
                 dtype="uint8", all_touched=True).astype(bool) & m
_lab, _n = ndimage.label(rivm, structure=np.ones((3, 3), bool))  # keep WHOLE river polygons that rise above +3 m
_hi = ndimage.maximum(np.where(zf > 90, -99.0, zf), _lab, range(1, _n + 1))
rivm = np.isin(_lab, np.where(np.asarray(_hi) > 3.0)[0] + 1)  # (below +3 m, r2_below_3m already gives 50 m)
rows += tiled(polys(rivm), "r2_nhd_rivers", 2, -UNGATED, UNGATED, "50 m on every NHD StreamRiver / CanalDitch area")

# developed land, NLCD 2012 or 2025 (one mesh serves both beds)
dev = np.zeros((H, W), bool)
for f in (ROOT / "data/roughness_v4/nlcd_2012_v4.tif",
          Path("/scratch/tpj8/nj_bight_sfincs_data/modern_2026/nlcd/nlcd_2025_C1V2_v4.tif")):
    with rasterio.open(f) as src, WarpedVRT(src, crs=f"EPSG:{CRS}", transform=T, width=W, height=H,
                                             resampling=Resampling.mode) as v:
        dev |= np.isin(v.read(1), (21, 22, 23, 24))
dev &= m & (zlo <= 5.0) & (zhi >= -1.0)
rows += tiled(polys(dev), "r3_built_low", 3, -1.0, 5.0,
              "25 m on developed land (NLCD 2012 or 2025, classes 21-24) with bed -1..+5 m")
if ARGS.dev_buffer_m > 0:
    # distance from the patch the rule really refines (the cleaned mask cut to its own bed gate, not the superset)
    patch = clean(dev) & (zf >= -1.0) & (zf <= 5.0)
    lo, hi = ARGS.dev_buffer_z
    near = (ndimage.distance_transform_edt(~patch) * RES <= ARGS.dev_buffer_m) & m & (zlo <= hi)
    deep = ndimage.minimum_filter(zf, size=5) < lo if lo > -100 else None  # 50 m each way
    why = f"25 m within {ARGS.dev_buffer_m:.0f} m of that developed land, bed below {hi:+g} m, water included"
    why += "" if deep is None else f", not within 50 m of water deeper than {-lo:g} m"
    rows += tiled(polys(near, cut=deep), "r3_built_low_buffer", 3, -100.0, hi, why)

for f in ("rivers/narrow_channels_rule.geojson", "rivers/a12_rule.geojson"):
    g = gpd.read_file(HERE / f).to_crs(CRS).explode(index_parts=False)
    g = g[g.geom_type == "Polygon"]
    rows += g[COLUMNS].to_dict("records")

out = gpd.GeoDataFrame(rows, geometry="geometry", crs=f"EPSG:{CRS}")[COLUMNS]
assert set(out.geom_type) == {"Polygon"}, set(out.geom_type)
dst = ARGS.out or OUT / "refinement_rules.geojson"
tmp = dst.with_suffix(".tmp.geojson")
out.to_file(tmp, driver="GeoJSON")
tmp.replace(dst)
fam = out["name"].str.replace(r"_\d+(_\d+)?$", "", regex=True).str.replace(r"^river_4_.*", "river_4 (A12)", regex=True)
print(out.assign(fam=fam, km2=out.area / 1e6).groupby(["refinement_level", "fam"]).agg(
    rows=("name", "size"), km2=("km2", "sum"), zmin=("zmin", "min"), zmax=("zmax", "max")).round(1).to_string())
print(f"wrote {dst} ({len(out):,} rows)")
