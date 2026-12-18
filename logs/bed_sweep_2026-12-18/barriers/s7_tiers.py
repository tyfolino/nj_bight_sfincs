"""Which source holds a ridge? Sample the main tiers at candidate points (light; login node OK, < 2 GB).

    python -I s7_tiers.py <points.csv with lon,lat,id> <out.csv>
Every raster through its own affine + CRS (the merged beds are rotated).
"""

import os
import sys

os.environ.setdefault(
    "PROJ_DATA", "/home/tpj8/nj_sandy_sfincs/micromamba/envs/sfincs/share/proj"
)
import numpy as np
import pandas as pd
import pyproj  # noqa: F401
import rasterio
from pyproj import Transformer
from rasterio.windows import Window

R = "/cache/home/tpj8/nj_bight_sfincs/"
T = {
    "bed2012": R
    + "experiments/nj2w_bed2012_final/_subgrid_nj2_2012_final3/subgrid/dep_subgrid_merged.tif",
    "bed2026": R
    + "experiments/nj2w_bed2026_final/_subgrid_nj2_2026_final2/subgrid/dep_subgrid_merged.tif",
    "cudem_nj": R + "data/elevation_v3/cudem_nj_v3.vrt",
    "cudem_de": R + "data/elevation_v4/cudem_delaware_v4.vrt",
    "usace2010": R + "data/elevation_v3/usace_nj_2010_topobathy_v3.tif",
    "nj10ft": R + "data/elevation_v4/nj_10ft_dem_v4.tif",
    "cudem13": R + "data/elevation_v3/cudem13_v3.vrt",
    "dep3": R + "data/elevation_v4/dep3_v4.vrt",
    "modern_land": R + "data/elevation_modern_2026/nj2/modern_land_2026.tif",
    "modern_src": R + "data/elevation_modern_2026/nj2/modern_land_2026_source.tif",
    "bldg2012": R + "data/elevation_v4/bed_buildings_v4_cap10.tif",
    "bldg2026": R + "data/elevation_modern_2026/nj2/bed_buildings_hybrid_cap10_nj2.tif",
}
_o, _t = {}, {}


def sample(path, lon, lat, r=0):
    """max over a (2r+1)^2 pixel box around each point (r=0: the pixel)."""
    if path not in _o:
        _o[path] = rasterio.open(path)
    s = _o[path]
    k = s.crs.to_string() if s.crs else "EPSG:4326"
    if k not in _t:
        _t[k] = Transformer.from_crs(4326, s.crs, always_xy=True)
    x, y = _t[k].transform(lon, lat)
    out = []
    for xi, yi in zip(np.atleast_1d(x), np.atleast_1d(y)):
        c, rr = (~s.transform) * (xi, yi)
        c, rr = int(np.floor(c)), int(np.floor(rr))
        c0, r0 = max(c - r, 0), max(rr - r, 0)
        c1, r1 = min(c + r, s.width - 1), min(rr + r, s.height - 1)
        if c1 < c0 or r1 < r0:
            out.append(np.nan)
            continue
        a = s.read(1, window=Window(c0, r0, c1 - c0 + 1, r1 - r0 + 1)).astype("f8")
        if s.nodata is not None and np.isfinite(s.nodata):
            a[a == s.nodata] = np.nan
        a[(a < -1e3) | (a > 1e4)] = np.nan
        out.append(np.nanmax(a) if np.isfinite(a).any() else np.nan)
    return np.array(out)


if __name__ == "__main__":
    P = pd.read_csv(sys.argv[1])
    for k, p in T.items():
        P[k] = sample(
            p, P.lon.to_numpy(), P.lat.to_numpy(), r=0 if k == "modern_src" else 1
        )
    P.to_csv(sys.argv[2], index=False, float_format="%.3f")
    print(P.to_string())
