"""Redraw nj30's SnapWave area (step1c_tables.py rule 3: ocean-connected water of the computed area + 1 km) on the forced line moved 3 km at Cape Henlopen. Control first: the old line and area must give the
file as it is. Usage: wave_area.py <scratch dir with c_domain.npz, flood_fill_arrays_dilate.npz> [--write]"""
import sys
from pathlib import Path
import nj_sfincs  # noqa: F401
import geopandas as gpd, netCDF4, numpy as np, pyproj, rasterio, shapely
from rasterio.features import rasterize, shapes
from scipy import ndimage
from shapely.geometry import LineString, shape
from nj_sfincs import domain as D
SCR = Path(sys.argv[1]); DD = Path("data/nj30_design"); F = DD / "snapwave_area_nj30.geojson"; RES = 25.0; S8 = np.ones((3, 3), bool); tf = pyproj.Transformer.from_crs(4326, 32618, always_xy=True)
c = np.load(SCR / "c_domain.npz"); m = c["m"].astype(bool); T = rasterio.Affine(*c["T"]); H, W = c["shape"]; d0 = np.load(SCR / "flood_fill_arrays_dilate.npz"); H0, W0 = d0["shape"]; T0 = rasterio.Affine(*d0["T"])
r, q = int(round((T.f - T0.f) / RES)), int(round((T0.c - T.c) / RES)); zf = np.full((H, W), 99.0, "float32"); zf[r:r + H0, q:q + W0] = d0["zf"]
def area(m, line):
    water = m & (zf < 0.0); fl = LineString([tf.transform(lo, la) for _n, lo, la in D.read_waterlevel_line(Path(line))]); seed = rasterize([(fl.buffer(300), 1)], out_shape=(H, W), transform=T, fill=0, dtype="uint8").astype(bool)
    lab, _ = ndimage.label(water, structure=S8); k = np.unique(lab[seed & water]); oc = np.isin(lab, k[k > 0]); gr = (ndimage.distance_transform_edt(~oc) * RES <= 1000) & m; lab, _ = ndimage.label(gr, structure=S8); k = np.unique(lab[oc]); s = np.isin(lab, k[k > 0])
    g = [shape(a) for a, v in shapes(s.astype("uint8"), mask=s, transform=T) if v == 1]; return gpd.GeoDataFrame(geometry=[max(g, key=lambda p: p.area).simplify(RES)], crs=32618).to_crs(4326), s
old = gpd.read_file(F); a0, s0 = area(m, "data/nj3r_design/waterlevel_line_nj3r.csv"); u = lambda g: g.to_crs(32618).geometry.iloc[0]; dif = u(a0).symmetric_difference(u(old)).area
print("CONTROL old line and area against the file: differ by %.1f m2 of %.0f km2" % (dif, u(old).area / 1e6)); assert dif < 1e4, "the rule does not reproduce the file"
strip = shapely.difference(u(gpd.read_file(DD / "region_nj30_cape.geojson")), u(gpd.read_file(DD / "region_nj30.geojson"))); m1 = m | rasterize([(strip.buffer(RES), 1)], out_shape=(H, W), transform=T, fill=0, dtype="uint8", all_touched=True).astype(bool)  # one 25 m pixel wider: the strip was drawn through cell centres, so cells on its edge fell out
print("new strip %.2f km2, bed known on %.0f %% of its cells" % (strip.area / 1e6, 100 * (zf[m1 & ~m] < 90).mean())); a1, s1 = area(m1, DD / "waterlevel_line_nj30.csv"); lost, won = u(a0).difference(u(a1)).area, u(a1).difference(u(a0))
print("NEW area %.2f -> %.2f km2; gained %.2f km2 in lon/lat box %s; lost %.4f km2" % (u(a0).area / 1e6, u(a1).area / 1e6, won.area / 1e6, np.round(gpd.GeoSeries([won], crs=32618).to_crs(4326).total_bounds, 3), lost / 1e6))
with netCDF4.Dataset("experiments/nj30/_template_sealed/sfincs.nc") as d: x, y, f, z = (np.asarray(d[v][:]) for v in ("mesh2d_face_x", "mesh2d_face_y", "mask", "z"))
i0, i1 = shapely.contains_xy(u(old), x, y), shapely.contains_xy(u(a1), x, y); on = np.loadtxt("logs/sandy_nj30c_2026-12-27/mask_shift3000.csv", delimiter=",", skiprows=1, usecols=(0,), dtype=int); on = on[f[on] > 0]; b = on[~i1[on]]
print("model cells: gained", int((i1 & ~i0 & (f > 0)).sum()), "lost", int((i0 & ~i1 & (f > 0)).sum()), "| Cape cells inside: old", int(i0[on].sum()), "new", int(i1[on].sum()), "of", len(on), "| still outside, bed below 0:", int((z[b] < 0).sum())); [print("   outside", int(k), round(float(x[k])), round(float(y[k])), "z %.2f" % z[k]) for k in b[:12]]
l = np.flatnonzero(i0 & ~i1 & (f > 0)); print("   lost cells:", [(round(float(x[k])), round(float(y[k])), round(float(z[k]), 2)) for k in l])
o = np.flatnonzero(i1 & ~i0 & (f > 0) & ~np.isin(np.arange(len(f)), on)); print("   gained, active before the move:", len(o), "bed below 0:", int((z[o] < 0).sum()), "x %.0f..%.0f y %.0f..%.0f" % (x[o].min(), x[o].max(), y[o].min(), y[o].max()) if len(o) else "")
if "--write" in sys.argv: a1.to_file(F, driver="GeoJSON"); print("written", F)
