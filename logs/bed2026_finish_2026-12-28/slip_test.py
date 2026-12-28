"""Where did the 2024 lidar see dry land inside MAPPED water that R2 refused? Long Slip, and how common it is over the whole 2024 NE-NJ survey (sampled)."""
import json, numpy as np, rasterio, geopandas as gpd
from rasterio.features import rasterize
from shapely.geometry import box
from scipy import ndimage as nd
d = np.load("/scratch/tpj8/bed2026_long_slip.npz"); b = d["b"]; new = d["usgs_nj_ne6county_2024"]; old = d["usgs_nj_sdl5_2014_2014"]; r2 = d["taken_by_R2"]; print(d.files, new.shape)
W = "/scratch/tpj8/nj_bight_sfincs_data/bed_rules_nj30/masks/water_all.gpkg"
with rasterio.open("/scratch/tpj8/nj_bight_sfincs_data/bed_rules_nj30/products/2026/r2_lidar.tif") as r: crs = r.crs
g = gpd.read_file(W, bbox=tuple(gpd.GeoSeries([box(*b)], crs=26918).to_crs(gpd.read_file(W, rows=1).crs).total_bounds)).to_crs(26918)
t = rasterio.transform.from_origin(b[0], b[3], 1, 1); w = rasterize(g.geometry, new.shape, transform=t).astype(bool)
f = w & (new >= 0.7) & (old < 0) & np.isnan(r2); l, n = nd.label(nd.binary_opening(f, iterations=2)); s = np.bincount(l.ravel())[1:]
print("mapped water polygons", len(g), "| refused pixels dry in 2024, water in 2014:", f.sum(), "m2; patches > 200 m2:", [(int(q), i + 1) for i, q in enumerate(s) if q > 200])
k = int(s.argmax()) + 1; y, x = np.nonzero(l == k); v = new[l == k]
print("largest: x %.0f-%.0f y %.0f-%.0f area %d m2, ground p5/50/95 %s, below MHHW+0.3: %d" % (b[0] + x.min(), b[0] + x.max(), b[3] - y.max(), b[3] - y.min(), v.size, np.percentile(v, [5, 50, 95]).round(2), (v < 1).sum()))
for c in range(int(x.min()), int(x.max()), 60): yy = y[x == c]; print("   x %.0f canal y %.0f-%.0f (%d m wide) 2014 %.2f 2024 med %.2f min %.2f" % (b[0] + c, b[3] - yy.max(), b[3] - yy.min(), yy.size, np.nanmedian(old[yy, c]), np.nanmedian(new[yy, c]), np.nanmin(new[yy, c])))
