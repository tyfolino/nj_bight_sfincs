#!/usr/bin/env python
"""Manning overlay for the developed-land fix: NLCD 22-24 IN NEW JERSEY -> one street-level n, NaN elsewhere. 2026-11-03.

    python build_overlay.py [n]       writes data/roughness_v4/manning_developed_v4.tif (default n 0.04)

Why: 1.0.0 burns buildings into the bed (FINDINGS §55, 2026-09-03) AND keeps NLCD developed n 0.10 / 0.13, which
were tuned on 2026-05-25 on a model WITHOUT buildings to stand in for them (NLCD_CONUS_mapping.README.md). With
the blocks explicit, the street pixels should carry street roughness. Class 21 (open space, 0.03) is untouched.
NJ ONLY (user 11-03): the burned footprints are NJDEP's, NJ only, so on the far banks (PA, DE, Staten Island) the NLCD n
is the only building drag and stays. Clip = Census cb_2023 state boundary, STATEFP 34.
Painted with `rebuild_subgrid.py --manning-overlay manning_developed_v4 --manning-overlay manning_water_v4`
(water last, so lakes and rivers keep 0.02).
"""

import sys

import numpy as np
import rasterio

N = float(sys.argv[1]) if len(sys.argv) > 1 else 0.04
SRC = "data/roughness_v4/nlcd_2012_v4.tif"
DST = "data/roughness_v4/manning_developed_v4.tif"
with rasterio.open(SRC) as s:
    a = s.read(1)
    prof = s.profile
import geopandas as gpd
from rasterio.features import rasterize

st = gpd.read_file("zip://logs/power_exposure_2026-11-02/census/cb_2023_us_state_500k.zip")
nj = st[st.STATEFP == "34"].to_crs(prof["crs"])
in_nj = rasterize(((g, 1) for g in nj.geometry), out_shape=a.shape, transform=prof["transform"], fill=0, dtype="uint8") == 1
dev_all = np.isin(a, (22, 23, 24))
dev = dev_all & in_nj
out = np.where(dev, N, np.nan).astype("float32")
prof.update(dtype="float32", nodata=np.nan, compress="deflate", predictor=3)
with rasterio.open(DST + ".partial.tif", "w", **prof) as d:
    d.write(out, 1)
import os

os.replace(DST + ".partial.tif", DST)
px = abs(prof["transform"].a * prof["transform"].e) / 1e6
for c, n0 in ((22, 0.05), (23, 0.10), (24, 0.13)):
    print(f"class {c} in NJ: {int(((a == c) & in_nj).sum() * px):,} km2, n {n0} -> {N}")
print(f"NJ only: {int((dev_all & ~in_nj).sum() * px):,} km2 of developed land outside NJ keeps its NLCD n")
print(f"wrote {DST}; res {prof['transform'].a} m")
