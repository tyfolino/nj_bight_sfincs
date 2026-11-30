"""Lower-only (overlay_min) fix rasters for the ERROR sites in VERDICTS.md. North-up EPSG:32618, 4 m, nodata -9999.
Every source is sampled at pixel centres through its own CRS / affine (v1.1c's merged dep is ROTATED; rasterio.sample
goes through the affine). A pixel gets a value only where the rule holds AND the value is below the v1.1c bed."""
import json
from pathlib import Path
import numpy as np, pyproj, rasterio, yaml
from rasterio.transform import from_origin

REPO = Path("/cache/home/tpj8/nj_bight_sfincs"); L = Path(__file__).resolve().parent
OUT = Path("/scratch/tpj8/nj_bight_sfincs_data/elevation_v4/relevance_fix")  # = data/elevation_v4/relevance_fix
cat = yaml.safe_load(open(REPO / "data/data_catalog.yml"))
D = REPO / "data"
SRC = {"v11c": REPO / "experiments/v4_refreeze_swz/_subgrid_v1_1c/subgrid/dep_subgrid_merged.tif",
       "modern": REPO / "experiments/v4_refreeze_swz/_subgrid_modern2026/subgrid/dep_subgrid_merged.tif",
       "bz": Path("/scratch/tpj8/nj_bight_sfincs_data/modern_2026/derived/bluetopo_z_16m.tif"),
       "bc": Path("/scratch/tpj8/nj_bight_sfincs_data/modern_2026/derived/bluetopo_class_16m.tif")}
for k in ("dep3_v4", "gmrt_v4", "nj_10ft_dem_v4", "cudem_nj_v3", "usace_nj_2010_v3", "deck_fix_v4"):
    SRC[k] = D / cat[k]["uri"]
U = pyproj.Transformer.from_crs(4326, 32618, always_xy=True)
RES, ND = 4.0, -9999.0
_ds = {}
def sample(key, X, Y):
    p = SRC[key]
    r = _ds.setdefault(key, rasterio.open(p))
    t = pyproj.Transformer.from_crs(32618, r.crs, always_xy=True); x, y = t.transform(X, Y)
    v = np.array([s[0] for s in r.sample(zip(x, y))], float)
    if r.nodata is not None and not np.isnan(r.nodata): v[v == r.nodata] = np.nan
    v[(v < -1000) | (v > 5000)] = np.nan
    return v

def grid(lon0, lat0, lon1, lat1):
    x0, y0 = U.transform(lon0, lat0); x1, y1 = U.transform(lon1, lat1)
    xs = np.arange(min(x0, x1), max(x0, x1), RES) + RES / 2; ys = np.arange(max(y0, y1), min(y0, y1), -RES) - RES / 2
    XX, YY = np.meshgrid(xs, ys)
    return XX, YY, from_origin(xs[0] - RES / 2, ys[0] + RES / 2, RES, RES)

def box(lat, lon, half):
    dlat = half / 111000; dlon = half / (111000 * np.cos(np.radians(lat)))
    return lon - dlon, lat - dlat, lon + dlon, lat + dlat

RULES = {
 # name: (boxes, rule(vals) -> value array or nan, beds, note)
 "raritan_mouth_fix_v4": ([(-74.262, 40.529, -74.240, 40.557)],
    lambda v: np.where((np.abs(v["v11c"] - v["dep3_v4"]) < 0.05) & (v["dep3_v4"] > -0.95) & (v["dep3_v4"] < -0.65)
                       & np.isin(v["bc"], [1, 2, 3]) & (v["bz"] < v["v11c"] - 0.3), v["bz"], np.nan),
    "2012 + 2026", "BlueTopo (NOAA OCS, 16 m, NAVD88; contributor classes 1-3 = real surveys) where v1.1c is 3DEP's hydro-flattened water surface (-0.95..-0.65 m)"),
 "gmrt_gap_fix_v4": ([box(39.255, -74.998, 250), box(39.276, -74.981, 250)],
    lambda v: np.where((np.abs(v["v11c"] - v["gmrt_v4"]) < 0.3) & np.isfinite(v["nj_10ft_dem_v4"]) & (v["nj_10ft_dem_v4"] < v["v11c"] - 0.5),
                       v["nj_10ft_dem_v4"], np.nan),
    "2012", "NJ 10 ft lidar DEM (raw, below its zmin) where v1.1c falls through to GMRT 50 m (a 3-4 m GMRT ridge on the Delaware Bay shore)"),
 "nj36_deck_recut_v4": ([box(40.396, -73.981, 300)],
    lambda v: np.where(np.isfinite(v["deck_fix_v4"]) & (v["deck_fix_v4"] < v["v11c"] - 0.1), v["deck_fix_v4"], np.nan),
    "2012", "deck_fix_v4's cut at the NJ 36 Highlands-Sea Bright bridge, which deck_fix_v4b put back (user picker S01: real problem)"),
 "greategg_plug_fix_v4": ([box(39.330, -74.695, 200)],
    lambda v: np.where((np.abs(v["v11c"] - v["cudem_nj_v3"]) < 0.05) & np.isin(v["bc"], [1, 2, 3]) & (v["bz"] < v["v11c"] - 0.3), v["bz"], np.nan),
    "2012 + 2026", "BlueTopo class 1-3 (same-era surveys) where CUDEM holds a 72 m plug in the Great Egg Harbor River"),
 "barnegat_flat_fix_v4": ([box(39.772, -74.103, 250)],
    lambda v: np.where((np.abs(v["v11c"] - v["usace_nj_2010_v3"]) < 0.05) & (v["cudem_nj_v3"] < v["v11c"] - 0.2), v["cudem_nj_v3"], np.nan),
    "2012", "CUDEM where the USACE 2010 topobathy's flat water surface (-0.14 m) wins in Barnegat Bay"),
}
report = {}
for name, (boxes, rule, beds, note) in RULES.items():
    lon0 = min(b[0] for b in boxes); lat0 = min(b[1] for b in boxes); lon1 = max(b[2] for b in boxes); lat1 = max(b[3] for b in boxes)
    XX, YY, tr = grid(lon0, lat0, lon1, lat1)
    inbox = np.zeros(XX.shape, bool)
    for b in boxes:
        bx0, by0 = U.transform(b[0], b[1]); bx1, by1 = U.transform(b[2], b[3])
        inbox |= (XX >= min(bx0, bx1)) & (XX <= max(bx0, bx1)) & (YY >= min(by0, by1)) & (YY <= max(by0, by1))
    X, Y = XX[inbox], YY[inbox]
    need = {"v11c"} | {k for k in SRC if k in rule.__code__.co_consts or True}
    v = {k: sample(k, X, Y) for k in SRC}
    val = rule(v)
    val = np.where(np.isfinite(val) & (val < v["v11c"]), val, np.nan)
    arr = np.full(XX.shape, ND, np.float32); tmp = arr[inbox]; tmp[np.isfinite(val)] = val[np.isfinite(val)]; arr[inbox] = tmp
    p = OUT / f"{name}.tif"
    with rasterio.open(p, "w", driver="GTiff", height=arr.shape[0], width=arr.shape[1], count=1, dtype="float32",
                       crs="EPSG:32618", transform=tr, nodata=ND, compress="deflate") as w:
        w.write(arr, 1)
    m = np.isfinite(val)
    d = (val - v["v11c"])[m]
    report[name] = dict(path=str(p), beds=beds, note=note, pixels=int(m.sum()), area_ha=round(m.sum() * RES * RES / 1e4, 2),
                        lowering_p50=float(np.median(d)) if m.any() else None, lowering_min=float(d.min()) if m.any() else None,
                        new_bed_p50=float(np.median(val[m])) if m.any() else None)
    print(name, report[name], flush=True)
json.dump(report, open(L / "overlays.json", "w"), indent=1)
