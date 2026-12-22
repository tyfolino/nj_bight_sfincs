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

``--dev-buffer-m B`` (2026-12-22, logs/mesh_buffer_2026-12-22/; default 0 = off, output unchanged) adds a 25 m row family
(r3_built_low_buffer): everything computed below +5 m, water included at any depth, within B m of a developed-land patch,
so the 25 / 50 m jump does not sit on the bulkhead.
"""
from __future__ import annotations

import argparse
from pathlib import Path

_ap = argparse.ArgumentParser(description="rule refinement polygons (Table S3)")
_ap.add_argument("--dev-buffer-m", type=float, default=0.0, help="buffer around the developed-land patches [m]")
_ap.add_argument("--out", type=Path, default=None, help="output GeoJSON (default out/refinement_rules.geojson)")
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
rows += tiled(dom.intersection(fl.buffer(SURF_KM * 1e3)), "r3_surf_dune", 3, -8.0, 3.0,
              f"25 m on bed -8..+3 m within {SURF_KM:.0f} km of the forced sea line")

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


def polys(mask, min_px=4):
    mask = clean(mask, min_px)
    gs = [shape(g).simplify(RES / 2) for g, v in shapes(mask.astype("uint8"), mask=mask, transform=T) if v == 1]
    return shapely.make_valid(shapely.union_all(gs)) if gs else shapely.Polygon()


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
    near = (ndimage.distance_transform_edt(~patch) * RES <= ARGS.dev_buffer_m) & m & (zlo <= 5.0)
    rows += tiled(polys(near), "r3_built_low_buffer", 3, -100.0, 5.0,
                  f"25 m within {ARGS.dev_buffer_m:.0f} m of that developed land, bed below +5 m, water included")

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
