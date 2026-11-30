"""DRAFT §54 inland-water bed overlay for the A+ re-freeze, under the RECOMMENDED defaults
of DECISIONS.md — every default is a switch, so any answer on Tuesday is one re-run:

    python logs/inland_water_2026-10-05/draft_overlay.py                 # recommended
    python ... --no-clamp          # case 1: paint surface-depth only on pit pixels (no max)
    python ... --include-tidal     # case 2: keep the tidal items in the repaint
    python ... --manor-open        # case 3: treat Manor Lake as tide-connected (skip it)
    python ... --drop-low-lakes    # case 4: skip every lake with surface < 2.5 m
    python ... --out NAME.tif      # another file name (never overwrites)

Items = the 87 lakes + 7 river stretches active in A+ (logs/audit_v4_hot_plus_2026-10-05).
Target: LAKE = its polygon-median lidar surface (inventory surface_p50); RIVER = the
whole-polygon median lidar surface (5 m) - the gauge mean depth. CLAMP: paint only where
the target is above the premier's merged bed (3x3 max, so a nearest paint onto the subgrid
lattice cannot dig at a pixel edge) -> fills pits, never digs. Without the clamp: the 09-29
pixel pit test (bed <= 1.0, surface - bed >= 1.0). Output: EPSG:32618 3 m float32, sparse
tiled DEFLATE GeoTIFF, nodata -9999, + a per-item CSV. Painted by
``rebuild_subgrid.py --overlay <catalog key>`` (catalog text in DECISIONS.md).
"""
import argparse
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
import rasterio
from rasterio.enums import Resampling
from rasterio.features import rasterize
from rasterio.transform import from_origin
from rasterio.warp import reproject
from rasterio.windows import Window
from scipy import ndimage

ROOT = Path("/cache/home/tpj8/nj_bight_sfincs")
OUT = ROOT / "logs/inland_water_2026-10-05"
DST = ROOT / "data/elevation_v4/inland_water"
BED = ROOT / "experiments/v4_hot_plus/_template_sealed/subgrid/dep_subgrid_merged.tif"
RES = 3.0
NODATA = -9999.0
PIT_BED_MAX, PIT_DROP_MIN = 1.0, 1.0  # build_inland_water_v4 defaults

#: gauge mean depth per river stretch (logs/inland_water_v4_2026-09-29/gauge_depths.jsonl)
RIVER_DEPTH = {"R05": (0.28, "01478040 Christina nr Bear"), "R09": (0.32, "01480015 Red Clay nr Stanton"),
               "R59": (1.73, "01389890 Passaic at Dundee Dam"), "R40": (1.19, "01463500 Delaware at Trenton"),
               "R00": (0.30, "01483700 St Jones at Dover"), "R08": (0.28, "01478040 Christina nr Bear"),
               "R15": (0.30, "none measured (01467390 n=0); St Jones/Christina-size 0.30")}
MANOR = "L58"
LOW_LAKE_MAX = 2.5


def tidal_flags(ev):
    """Tidal = NWI says so over >= half the polygon, or the lowest lidar path to certainly
    tidal water never rises more than 0.1 m above the highest MHHW within 15 km."""
    mh = ev.mhhw_max15.fillna(ev.mhhw_navd)
    t_nwi = ev.nwi_tidal_frac.fillna(0) >= 0.5
    t_sill = ev.sill <= mh + 0.1
    return t_nwi | t_sill.fillna(False), mh


def warp_bed(tr, shape):
    a = np.full(shape, np.nan, np.float32)
    with rasterio.open(BED) as r:
        reproject(rasterio.band(r, 1), a, dst_transform=tr, dst_crs="EPSG:32618",
                  resampling=Resampling.nearest, src_nodata=r.nodata, dst_nodata=np.nan)
    a[(a < -1e4) | (a > 1e4)] = np.nan
    return a


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-clamp", action="store_true")
    ap.add_argument("--include-tidal", action="store_true")
    ap.add_argument("--manor-open", action="store_true")
    ap.add_argument("--drop-low-lakes", action="store_true")
    ap.add_argument("--out", default="inland_water_bed_v4_draft.tif")
    a = ap.parse_args()
    out = DST / a.out
    if out.exists():
        raise SystemExit(f"{out} exists — pick another --out (never overwritten)")

    items = gpd.read_file(OUT / "items_aplus.gpkg").set_index("item")
    ev = pd.read_csv(OUT / "evidence_aplus.csv", index_col=0)
    tidal, mh = tidal_flags(ev)
    rows = []
    for it, r in items.iterrows():
        o = {"item": it, "kind": r.kind, "name": r["name"], "nhd_id": r.nhd_id, "lon": r.lon, "lat": r.lat,
             "km2_in_model": r.km2, "surface": r.surface, "lidar_surface_polygon_p50": ev.loc[it, "lidar_surface_p50"],
             "mhhw_navd88": mh.loc[it], "lidar_sill": ev.loc[it, "sill"],
             "nwi_codes": ev.loc[it, "nwi_codes"], "nwi_tidal_frac": ev.loc[it, "nwi_tidal_frac"],
             "nid_dams_300m": ev.loc[it, "nid_dams_300m"], "tidal_evidence": bool(tidal.loc[it])}
        reason = ""
        if tidal.loc[it] and not a.include_tidal:
            reason = "excluded: tidal (case 2)"
        if it == MANOR and a.manor_open:
            reason = "excluded: Manor Lake treated as tide-connected (case 3)"
        if a.drop_low_lakes and r.kind == "lake" and r.surface < LOW_LAKE_MAX:
            reason = "excluded: low-surface lake (case 4)"
        if r.kind == "lake":
            target, depth, dsrc = float(r.surface), 0.0, "lake: zero depth"
        else:
            depth, dsrc = RIVER_DEPTH[it]
            target = float(ev.loc[it, "lidar_surface_p50"]) - depth
        o.update(target_bed=round(target, 2), depth_m=depth, depth_source=dsrc, decision=reason or "REPAINT")
        rows.append((o, r.geometry, target))
    df = pd.DataFrame([x[0] for x in rows])

    # grid: union bounds of repainted items, snapped to RES
    keep = [(o, g, t) for o, g, t in rows if o["decision"] == "REPAINT"]
    b = np.array([g.bounds for _, g, _ in keep])
    x0 = np.floor(b[:, 0].min() / RES) * RES - 30
    y1 = np.ceil(b[:, 3].max() / RES) * RES + 30
    x1 = np.ceil(b[:, 2].max() / RES) * RES + 30
    y0 = np.floor(b[:, 1].min() / RES) * RES - 30
    W, H = int((x1 - x0) / RES), int((y1 - y0) / RES)
    T = from_origin(x0, y1, RES, RES)
    prof = dict(driver="GTiff", width=W, height=H, count=1, dtype="float32", crs="EPSG:32618",
                transform=T, nodata=NODATA, tiled=True, blockxsize=256, blockysize=256,
                compress="DEFLATE", predictor=3, BIGTIFF="YES", SPARSE_OK="TRUE")
    tmp = out.with_name("." + out.name + ".part")
    stats = {}
    with rasterio.open(tmp, "w+", **prof) as dst:
        for o, g, target in keep:
            gx0, gy0, gx1, gy1 = g.bounds
            c0 = int((gx0 - x0) // RES) - 2
            r0 = int((y1 - gy1) // RES) - 2
            c1 = int(np.ceil((gx1 - x0) / RES)) + 2
            r1 = int(np.ceil((y1 - gy0) / RES)) + 2
            win = Window(c0, r0, c1 - c0, r1 - r0)
            wt = rasterio.windows.transform(win, T)
            shp = (r1 - r0, c1 - c0)
            inside = rasterize([(g, 1)], out_shape=shp, transform=wt, all_touched=False).astype(bool)
            bed = warp_bed(wt, shp)
            if a.no_clamp:
                paint = inside & (bed <= PIT_BED_MAX) & (target - bed >= PIT_DROP_MIN)
            else:
                bmax = ndimage.maximum_filter(np.where(np.isfinite(bed), bed, 99.0), size=3)
                paint = inside & (target > bmax)
            cur = dst.read(1, window=win)
            new = np.where(paint, np.float32(target), cur)
            dst.write(new.astype(np.float32), 1, window=win)
            dz = (target - bed)[paint]
            # what the alternatives would do on the same pixels (for case 1)
            pit = inside & (bed <= PIT_BED_MAX) & (target - bed >= PIT_DROP_MIN)
            dig = inside & np.isfinite(bed) & (bed > target)
            stats[o["item"]] = dict(
                painted_km2=round(paint.sum() * RES * RES / 1e6, 4),
                raise_m_p50=round(float(np.median(dz)), 2) if dz.size else np.nan,
                storage_removed_m3=round(float(dz.sum() * RES * RES)),
                pit_test_km2=round(pit.sum() * RES * RES / 1e6, 4),
                clamp_extra_km2=round((paint & ~pit).sum() * RES * RES / 1e6, 4) if not a.no_clamp else 0.0,
                replace_would_dig_km2=round((dig & pit).sum() * RES * RES / 1e6, 4),
                polygon_wide_replace_would_dig_km2=round(dig.sum() * RES * RES / 1e6, 4),
            )
    tmp.rename(out)
    st = pd.DataFrame.from_dict(stats, orient="index")
    st.index.name = "item"
    df = df.set_index("item").join(st)
    csv = OUT / (Path(a.out).stem + "_items.csv")
    df.to_csv(csv)
    rep = df[df.decision == "REPAINT"]
    print(f"{out}: {len(rep)} items ({(rep.kind == 'lake').sum()} lakes, {(rep.kind == 'river').sum()} river "
          f"stretches), painted {rep.painted_km2.sum():.3f} km2, storage removed "
          f"{rep.storage_removed_m3.sum() / 1e6:.2f} Mm3; excluded {len(df) - len(rep)}")
    print(df.decision.value_counts().to_string())
    print(f"per-item table: {csv}")


if __name__ == "__main__":
    main()
