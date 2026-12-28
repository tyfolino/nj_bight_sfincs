"""Inside the tip of the cape: which source digs the deep water 3.0 has and 2.x has not?"""
import numpy as np, rasterio
from pyproj import Transformer
B = "/scratch/tpj8/nj_bight_sfincs_data/bed_rules_nj30/products/2012/"; X, Y = Transformer.from_crs(4326, 32618, always_xy=True).transform(-75.0880, 38.8010)
F = {"composed": B + "pass1.tif", "source id": B + "pass1_src.tif", "lidar": B + "r2_lidar.tif", "bluetopo": B + "r3_bluetopo.vrt", "chart": B + "r3_enc.tif", "chart limit": B + "r3_enc_limit.tif", "dem_lower": B + "r3_dem_lower.tif", "cudem delaware": "data/elevation_v4/cudem_delaware_v4.vrt", "cudem nj": "data/elevation_v3/cudem_nj_v3.vrt"}
gx, gy = np.meshgrid(np.arange(-600, 101, 50), np.arange(600, 149, -50))
for k, p in F.items():
    with rasterio.open(p) as r:
        t = Transformer.from_crs(32618, r.crs, always_xy=True); v = np.array([q[0] for q in r.sample(zip(*t.transform(X + gx.ravel(), Y + gy.ravel())))], float); v[(v == r.nodata) | (np.abs(v) > 1e3)] = np.nan
    print("\n" + k); print("\n".join(" ".join("   . " if np.isnan(q) else f"{q:5.1f}" for q in row) for row in v.reshape(gx.shape)))
