"""Compare the globato Hudson test DEM with its two local inputs (run from globato_test/)."""
import glob
import sys

import numpy as np
import rasterio
from rasterio.warp import reproject, Resampling

stem = sys.argv[1] if len(sys.argv) > 1 else "hudson_n40x72_w074x04"
with rasterio.open(f"{stem}.tif") as d:
    dem = d.read(1, masked=True)
    T = d.transform
    crs = d.crs
with rasterio.open(f"{stem}_stack.tif") as d:
    st = {d.descriptions[i]: d.read(i + 1) for i in range(d.count)}
with rasterio.open(f"{stem}_provenance.tif") as d:
    prov = d.read(1)


def onto(f, method):
    with rasterio.open(f) as s:
        dst = np.full(dem.shape, np.nan, "float32")
        reproject(rasterio.band(s, 1), dst, dst_transform=T, dst_crs=crs,
                  dst_nodata=np.nan, resampling=method)
    return dst


eh = onto("in/ehydro_hudson_utm.tif", Resampling.average)
cu = onto("in/cudem_hudson.tif", Resampling.average)
m = np.isfinite(eh)
print("DEM", dem.shape, "eHydro-covered px", int(m.sum()))
print("stack weight values", np.unique(np.round(st["weight"], 3)))
print("provenance bitmask values", np.unique(prov, return_counts=True))
for name, ref in [("eHydro", eh), ("CUDEM", cu)]:
    dz = dem.filled(np.nan) - ref
    for lab, sel in [("on eHydro px", m), ("off eHydro px", ~m)]:
        v = dz[sel]
        v = v[np.isfinite(v)]
        if v.size:
            print(f"DEM - {name} {lab}: n {v.size} median {np.median(v):+.3f} "
                  f"p5 {np.percentile(v, 5):+.3f} p95 {np.percentile(v, 95):+.3f}")
w3 = st["weight"] >= 2.9
print("px where stack weight==3:", int(w3.sum()), " of which eHydro-covered:", int((w3 & m).sum()))
for f in sorted(glob.glob(f"{stem}_sources_temp_masks/*_mask.tif")):
    with rasterio.open(f) as s:
        print(f.split("/")[-1], s.tags().get("GLOBATO_SOURCE_ID"), "px", int(s.read(1).sum()))
