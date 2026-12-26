"""Step 1 (after step1c): the offshore wave band that the mesh FRAME must include (Fable review 12-19, finding 2).

    wave band = sea side of the forced line, bed no deeper than -35 m (the deep side of SnapWave's 20-35 m boundary
                depth band) on GMRT, connected to the line, from 10 km south of the line's south end (S-SE waves reach the
                Delaware mouth) to the line's offshore closure in the north.
                SnapWave-only (SFINCS never computes it); 200 m base cells, no refinement row.

The frame is the rotated bounding rectangle of computed area + band. The SnapWave seaward boundary itself (a
grid-aligned staircase in 20-35 m of water) is placed on the final frame when the domain entry is wired; this
script only checks that the band holds today's 69 SnapWave boundary points and writes its outline.

    PYTHONPATH=$PWD python logs/grid_rules_2026-12-20_rulebed/step1/wave_band_nj3.py
"""

from __future__ import annotations

import sys
from pathlib import Path

import nj_sfincs  # noqa: F401
import geopandas as gpd
import numpy as np
import pyproj
import rasterio
from rasterio.features import shapes
from scipy import ndimage
from shapely.geometry import LineString, shape

from nj_sfincs import domain as D

sys.path.insert(0, str(Path(__file__).resolve().parent))
from forced_line_nj3 import nj3_domain  # noqa: E402

ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).resolve().parent / "out_c"
SCR = Path("/scratch/tpj8/grid_rules_2026-12-20_rulebed")
CRS, RES, ZDEEP = 32618, 25.0, -35.0
S8 = np.ones((3, 3), bool)
tf = pyproj.Transformer.from_crs(4326, CRS, always_xy=True)
log = open(OUT / "wave_band_nj3.txt", "w")


def say(*a):
    s = " ".join(str(x) for x in a)
    print(s, flush=True)
    log.write(s + "\n")


# The band's own 100 m grid on GMRT v4 (the public shelf product; MSL, ~50 m), so it does not depend on the old bed
# frame (Fable re-check 12-19: the first version stopped at that frame's edge in 24 m of water, and was circular).
RESB = 100.0
GMRT = ROOT / "data/elevation_v4/gmrt_v4.tif"
with rasterio.open(GMRT) as g:
    gl, gb, gr, gt = g.bounds
xs_, ys_ = tf.transform([gl, gr, gl, gr], [gb, gb, gt, gt])
x0b, y1b = np.floor(min(xs_) / 1e3) * 1e3, np.ceil(max(ys_) / 1e3) * 1e3
W, H = int((np.ceil(max(xs_) / 1e3) * 1e3 - x0b) / RESB), int((y1b - np.floor(min(ys_) / 1e3) * 1e3) / RESB)
T = rasterio.Affine(RESB, 0, x0b, 0, -RESB, y1b)
from rasterio.enums import Resampling  # noqa: E402
from rasterio.vrt import WarpedVRT  # noqa: E402

with rasterio.open(GMRT) as g, WarpedVRT(g, crs=f"EPSG:{CRS}", transform=T, width=W, height=H,
                                         resampling=Resampling.average, nodata=np.nan, dtype="float32") as v:
    zb = v.read(1)
inframe = np.isfinite(zb)
dom = nj3_domain()
line = D.read_waterlevel_line(dom.waterlevel_line)
sea = D.sea_polygon(dom)
from shapely.geometry import Polygon  # noqa: E402
from rasterio.features import rasterize  # noqa: E402

sx, sy = tf.transform([c[0] for c in sea[1]], [c[1] for c in sea[1]])
seam = rasterize([(Polygon(zip(sx, sy)).buffer(0), 1)], out_shape=(H, W), transform=T, fill=0,
                 dtype="uint8").astype(bool)
lat_lo = min(line[0][2], line[-1][2]) - 0.09  # 10 km south of the line's south end; north: the line's closure
fl = LineString([tf.transform(lo, la) for _n, lo, la in line])
yc = T.f - (np.arange(H) + 0.5) * RESB
xc = T.c + (np.arange(W) + 0.5) * RESB
inv = pyproj.Transformer.from_crs(CRS, 4326, always_xy=True)
_, lat_rows = inv.transform(np.full(H, xc.mean()), yc)
latok = (lat_rows >= lat_lo)[:, None]
cand = seam & inframe & (zb >= ZDEEP) & latok
lab, _ = ndimage.label(cand, structure=S8)
seed = rasterize([(fl.buffer(100), 1)], out_shape=(H, W), transform=T, fill=0, dtype="uint8").astype(bool)
ids = np.unique(lab[seed & cand])
band = np.isin(lab, ids[ids > 0])
band = ndimage.binary_fill_holes(band)
say(f"wave band: {band.sum() * RESB * RESB / 1e6:,.0f} km2 (sea side of the line, bed >= {ZDEEP:.0f} m, "
    f"from lat {lat_lo:.3f}; GMRT); band cells on the GMRT edge: {int((band[[0, -1], :].sum() + band[:, [0, -1]].sum()))}")
# 12-20: the null-repeat run was retired off scratch; the premier's snapwave.bnd is the same file (md5 457f7864)
b = np.loadtxt(ROOT / "experiments/nj2w_bed2012_final/p4-premier+river-iv+struct-cohansey-checkvalve"
               "+weir-dikes-levees+weir-seabright/snapwave.bnd")
rr = ((T.f - b[:, 1]) / RESB).astype(int)
cc = ((b[:, 0] - T.c) / RESB).astype(int)
ok = (rr >= 0) & (rr < H) & (cc >= 0) & (cc < W)
inb = np.zeros(len(b), bool)
inb[ok] = band[rr[ok], cc[ok]]
zp = np.full(len(b), np.nan)
zp[ok] = zb[rr[ok], cc[ok]]
say(f"today's {len(b)} SnapWave boundary points: inside the band {inb.sum()}; bed at the points p0/p50/p100 "
    f"{np.nanpercentile(zp, [0, 50, 100]).round(1)} m")
for i in np.where(~inb)[0]:
    lo, la = inv.transform(b[i, 0], b[i, 1])
    say(f"   outside: ({lo:.4f}, {la:.4f}) bed {zp[i]:.1f} m")
geoms = [shape(g) for g, v in shapes(band.astype("uint8"), mask=band, transform=T) if v == 1]
P = max(geoms, key=lambda g: g.area)
gpd.GeoDataFrame(geometry=[P.simplify(RESB)], crs=CRS).to_crs(4326).to_file(OUT / "wave_band_nj3.geojson",
                                                                           driver="GeoJSON")
say(f"wrote out_c/wave_band_nj3.geojson ({len(geoms)} pieces, largest {P.area / 1e6:,.0f} km2)")
log.close()
