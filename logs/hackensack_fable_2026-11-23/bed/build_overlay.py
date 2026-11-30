"""Design rasters for a LOWER-ONLY Hackensack channel overlay (apply as <key>:min with scripts/rebuild_subgrid.py --overlay).
Nothing here touches the repo's catalog, beds or subgrids. Outputs -> /scratch/.../hackensack_bed_2026-11-23/overlay/.

  hackensack_h03725_v1.tif        central: NOS H03725 (1915) as gridded by NOAA BlueTopo (contributors H03725 + H03725.interpolated),
                                  NAVD88, minus 0.2233 m (the repo's 1915 MLW epoch correction, download_nos_hydro_v4.py)
  hackensack_h03725_cap11ft_v1.tif  conservative: the same, but no deeper than the 1971 controlling depth (11 ft MLLW = -4.40 m NAVD88)
  hackensack_drgare1971_v1.tif    fallback above Little Ferry: ENC dredged area (DRVAL1 3.3 m, 1971) as a flat channel floor
Guards (all three): water-only (z < -1 m); painted only where the CURRENT bed pixel is below 0 m NAVD88 (never carves land or a berm:
H03725's horizontal datum is 'undetermined') and only where it is > 0.25 m below the current bed.
"""
import glob, json, os
import numpy as np, rasterio
from rasterio.transform import from_origin
from rasterio.features import rasterize
import xml.etree.ElementTree as ET
import geopandas as gpd, pandas as pd
REPO = "/cache/home/tpj8/nj_bight_sfincs"; HERE = REPO + "/logs/hackensack_fable_2026-11-23/bed"
D = "/scratch/tpj8/nj_bight_sfincs_data/hackensack_bed_2026-11-23"; O = D + "/overlay"; os.makedirs(O, exist_ok=True)
EPOCH = -0.2233; CAP = -(11 * 0.3048) - 1.047   # MLLW at Route 3 (vdatum_mllw_hackensack_charted.csv) -> -4.40
BED = {"2012": REPO + "/experiments/nj2w_bed2012/_subgrid_nj2_2012/subgrid/dep_subgrid_merged.tif",
       "2026": REPO + "/experiments/nj2w_bed2026/_subgrid_nj2_2026/subgrid/dep_subgrid_merged.tif"}
def bed_at(path, X, Y):
    with rasterio.open(path) as r:
        v = np.array([q[0] for q in r.sample(zip(X, Y))], "f4")
    v[(v < -900) | (v > 9000)] = np.nan; return v
def write(name, z, tr, note):
    p = f"{O}/{name}.tif"; tmp = p + ".tmp"
    a = np.where(np.isfinite(z), z, -9999.0).astype("f4")
    with rasterio.open(tmp, "w", driver="GTiff", height=a.shape[0], width=a.shape[1], count=1, dtype="float32", crs="EPSG:32618", transform=tr,
                       nodata=-9999.0, compress="deflate", tiled=True) as w:
        w.write(a, 1); w.update_tags(SOURCE=note, UNIT="m+NAVD88", SCRIPT="logs/hackensack_fable_2026-11-23/bed/build_overlay.py", APPLY="--overlay <key>:min (lower-only)")
    os.replace(tmp, p); return p
log = []
# ---- H03725 from BlueTopo
tifs = [t for t in sorted(glob.glob(D + "/bluetopo/*.tiff")) if "BH4XC5FL" in t or "BH4XC5FM" in t]
mos = None
for t in tifs:
    with rasterio.open(t) as r:
        z = r.read(1); c = r.read(3).astype(np.int64); tr = r.transform
    rat = ET.parse(t + ".aux.xml").getroot().find(".//GDALRasterAttributeTable"); names = [f.find("Name").text for f in rat.findall("FieldDefn")]
    ids = [int(float(x.findall("F")[0].text)) for x in rat.findall("Row") if (dict(zip(names, [f.text for f in x.findall("F")])).get("source_survey_id") or "").startswith("H03725")]
    k = np.isin(c, ids) & (z < 9000)
    log.append(f"{os.path.basename(t)}: H03725 contributor ids {ids}, pixels {int(k.sum())} ({k.sum()*16/1e6:.3f} km2)")
    if not k.any(): continue
    rr, cc = np.nonzero(k); r0, r1, c0, c1 = rr.min(), rr.max() + 1, cc.min(), cc.max() + 1
    zz = np.where(k, z + EPOCH, np.nan)[r0:r1, c0:c1]; t2 = tr * tr.translation(c0, r0)
    assert mos is None, "expected one tile only"; mos = (zz, t2)
z, tr = mos; H, W = z.shape
cc, rr = np.meshgrid(np.arange(W) + 0.5, np.arange(H) + 0.5); X, Y = tr * (cc.ravel(), rr.ravel())
ok = np.isfinite(z.ravel()); b12 = np.full(z.size, np.nan, "f4"); b26 = b12.copy()
b12[ok] = bed_at(BED["2012"], np.asarray(X)[ok], np.asarray(Y)[ok]); b26[ok] = bed_at(BED["2026"], np.asarray(X)[ok], np.asarray(Y)[ok])
b12 = b12.reshape(z.shape); b26 = b26.reshape(z.shape)
log.append(f"H03725 grid: {W}x{H} at 4 m; bed2026 - bed2012 on its pixels: max |d| {np.nanmax(np.abs(b26-b12)):.3f} m, share |d|>0.05 m {np.nanmean(np.abs(b26-b12)>0.05):.4f}")
def guard(zz, bed): return np.where((zz < -1.0) & (bed < 0.0) & (zz < bed - 0.25), zz, np.nan)
for tag, zz in (("hackensack_h03725_v1", z), ("hackensack_h03725_cap11ft_v1", np.maximum(z, CAP))):
    g = guard(zz, b12); g26 = guard(zz, b26)
    p = write(tag, g, tr, "NOS H03725 (1915, lead line, MLW) via NOAA BlueTopo BH4XC5FL 2026-10-13, NAVD88, epoch -0.2233 m" + ("; capped at -4.40 m (11 ft MLLW, 1971)" if "cap" in tag else ""))
    d = (b12 - g)[np.isfinite(g)]
    log.append(f"{tag}: painted {np.isfinite(g).sum()*16/1e6:.3f} km2 (2026 bed guard: {np.isfinite(g26).sum()*16/1e6:.3f}); lowering p10/50/90/max {np.percentile(d,10):.2f}/{np.median(d):.2f}/{np.percentile(d,90):.2f}/{d.max():.2f} m; "
               f"volume below the old bed {d.sum()*16/1e6:.2f} Mm3; overlay z min/median {np.nanmin(g):.1f}/{np.nanmedian(g):.1f}; file {p} ({os.path.getsize(p)/1e3:.0f} kB)")
    rr_, cc_ = np.nonzero(np.isfinite(g)); xs, ys = tr * (cc_ + 0.5, rr_ + 0.5)
    from pyproj import Transformer
    lo, la = Transformer.from_crs(32618, 4326, always_xy=True).transform(np.asarray(xs), np.asarray(ys)); log.append(f"   extent lon {lo.min():.4f}..{lo.max():.4f} lat {la.min():.4f}..{la.max():.4f}")
# ---- ENC dredged area above Little Ferry
dr = gpd.read_file(HERE + "/enc_DRGARE.geojson"); dr = dr[dr.SORDAT.astype(str).str.startswith("1971")].to_crs(32618)
ml = pd.read_csv(REPO + "/data/elevation_v4/riverbeds/vdatum_mllw_hackensack_charted.csv").dropna()
x0, y0, x1, y1 = dr.total_bounds; x0, y1 = np.floor(x0 / 4) * 4, np.ceil(y1 / 4) * 4; W2, H2 = int((x1 - x0) / 4) + 2, int((y1 - y0) / 4) + 2
tr2 = from_origin(x0, y1, 4, 4); m = rasterize([(g, 1) for g in dr.geometry], out_shape=(H2, W2), transform=tr2, fill=0, dtype="uint8").astype(bool)
cc, rr = np.meshgrid(np.arange(W2) + 0.5, np.arange(H2) + 0.5); X, Y = tr2 * (cc.ravel(), rr.ravel())
lat = Transformer.from_crs(32618, 4326, always_xy=True).transform(np.asarray(X), np.asarray(Y))[1]
zf = (-3.3 + np.interp(lat, ml.lat, ml.mllw_navd88_m)).reshape(m.shape).astype("f4"); zf[~m] = np.nan
b = np.full(zf.size, np.nan, "f4"); k = m.ravel(); b[k] = bed_at(BED["2012"], np.asarray(X)[k], np.asarray(Y)[k]); b = b.reshape(zf.shape)
g = guard(zf, b); p = write("hackensack_drgare1971_v1", g, tr2, "NOAA ENC US5NYCFF/US5NYCGF DRGARE, DRVAL1 3.3 m below MLLW, SORDAT 1971-02 (Chart 12337), MLLW->NAVD88 from vdatum_mllw_hackensack_charted.csv")
d = (b - g)[np.isfinite(g)]
log.append(f"hackensack_drgare1971_v1: ENC polygon {m.sum()*16/1e6:.3f} km2, painted {np.isfinite(g).sum()*16/1e6:.3f} km2, floor {np.nanmin(zf):.2f}..{np.nanmax(zf):.2f} m NAVD88; lowering p10/50/90 {np.percentile(d,10):.2f}/{np.median(d):.2f}/{np.percentile(d,90):.2f} m; file {p}")
open(HERE + "/build_overlay.log", "w").write("\n".join(log) + "\n"); print("\n".join(log))
