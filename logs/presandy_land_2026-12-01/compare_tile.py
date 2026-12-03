"""Compare one USGS NED 1/9" pre-Sandy tile against the 2012 bed's LAND source tiers.

Everything is put on the CUDEM 1/9" tile's own grid (NAD83 geographic, north-up, 8112 x 8112):
CUDEM tiles and NED 1/9" tiles share the 0.25 deg + 6 px overlap layout, so the pre-Sandy tile is
a nearest-neighbour copy. The other tiers are warped onto it with nearest (WarpedVRT, windowed):
no rotated subgrid raster is read.

"Current 2012-bed land" = the 2012 bed's base tiers in the final3 recipe's priority order, land
tiers only (the eHydro / riverbed tiers above them are channel beds):
    usace_nj_2010_v3 (NCMP 2010 beach/dune) > coned_sw_raritan > cudem_nj_v3 tile
    > nj_10ft_dem_v4 (zmin 0.001) [> cudem13 / 3DEP / GMRT: not reached on land in these tiles]
The overlays (buildings +10 m, lower-only water rules, decks, ...) are NOT applied: they would sit on
top of either land source the same way.

Land above high tide (the user's swap domain) = the project's normally-dry rule
(nj_sfincs/normal_surface.py) applied to BOTH surfaces:
    not NHD-mapped water, no lake pool, ground >= MHHW (VDatum; 0 m NAVD88 where MHHW undefined)

Usage (cudem env):
    python -I compare_tile.py <tile_id> <pre_img> <cudem_tif> <geoid_add_m> <out_dir>
"""

import json
import sys
from pathlib import Path

import numpy as np
import rasterio
from rasterio.enums import Resampling
from rasterio.features import rasterize
from rasterio.vrt import WarpedVRT
from scipy import ndimage

REPO = Path("/cache/home/tpj8/nj_bight_sfincs")
D = REPO / "data"
NCMP = D / "elevation_v3/usace_nj_2010_topobathy_v3.tif"
CONED = D / "elevation_v1_5/coned_sw_raritan.tif"
NJ10 = D / "elevation_v4/nj_10ft_dem_v4.tif"
MHHW = D / "normal_surface_v4/mhhw_navd88_v4.tif"
WMASK = D / "normal_surface_v4/water_mask_v4.tif"
POOL = D / "normal_surface_v4/lake_pool_v4.tif"
BLD = D / "elevation_v4/bed_buildings_v4_cap10.tif"
POWER = [D / "power_infra/plant_polygons.geojson", D / "power_infra/substation_polygons.geojson"]


def warp_to(path, prof, src_crs=None, fill=np.nan):
    """Nearest-neighbour warp of `path` onto the grid in `prof`; NaN outside / nodata."""
    with rasterio.open(path) as src:
        kw = {}
        if src.crs is None and src_crs:
            kw["src_crs"] = src_crs
        with WarpedVRT(
            src,
            crs="EPSG:4269",
            transform=prof["transform"],
            width=prof["width"],
            height=prof["height"],
            resampling=Resampling.nearest,
            **kw,
        ) as vrt:
            a = vrt.read(1, masked=True)
    out = a.astype("float32").filled(fill)
    return out


def read_cudem(path):
    with rasterio.open(path) as src:
        prof = {"transform": src.transform, "width": src.width, "height": src.height}
        a = src.read(1, masked=True).astype("float32").filled(np.nan)
    return a, prof


def stats(d):
    d = d[np.isfinite(d)]
    if d.size == 0:
        return {"n": 0}
    p = np.percentile(d, [5, 25, 50, 75, 95])
    return {
        "n": int(d.size),
        "km2": None,
        "median": round(float(p[2]), 3),
        "p5": round(float(p[0]), 3),
        "p25": round(float(p[1]), 3),
        "p75": round(float(p[3]), 3),
        "p95": round(float(p[4]), 3),
        "mean": round(float(d.mean()), 3),
        "nmad": round(float(1.4826 * np.median(np.abs(d - p[2]))), 3),
        "frac_abs_gt_0.25": round(float((np.abs(d) > 0.25).mean()), 4),
        "frac_abs_gt_0.5": round(float((np.abs(d) > 0.5).mean()), 4),
        "frac_abs_gt_1": round(float((np.abs(d) > 1.0).mean()), 4),
    }


def flat_fraction(a, sel):
    """Share of `sel` pixels whose 3x3 neighbourhood is exactly flat (hydro-flattened water)."""
    f = np.where(np.isfinite(a), a, -1e6)
    rng = ndimage.maximum_filter(f, 3) - ndimage.minimum_filter(f, 3)
    flat = (rng == 0) & np.isfinite(a)
    return round(float(flat[sel].mean()), 4) if sel.any() else None


def main(tile, pre_img, cudem_tif, geoid_add, out_dir):
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    cud, prof = read_cudem(cudem_tif)
    t = prof["transform"]
    px_km2 = None  # computed below from latitude
    pre_raw = warp_to(pre_img, prof)
    pre = pre_raw + geoid_add  # onto GEOID12B (the CUDEM / NJ 10 ft land's geoid)
    ncmp = warp_to(NCMP, prof)
    coned = warp_to(CONED, prof)
    nj10 = warp_to(NJ10, prof)
    nj10[~(nj10 >= 0.001)] = np.nan  # the recipe's zmin 0.001 (it reads 0 over water)

    cur = np.full_like(cud, np.nan)
    src = np.zeros(cud.shape, "uint8")  # 1 NCMP, 2 CoNED, 3 CUDEM, 4 NJ 10 ft
    for code, a in ((4, nj10), (3, cud), (2, coned), (1, ncmp)):  # lowest priority first
        ok = np.isfinite(a)
        cur[ok] = a[ok]
        src[ok] = code
    del ncmp, coned, nj10

    mhhw = warp_to(MHHW, prof)
    wmask = warp_to(WMASK, prof, fill=0) == 1
    pool = np.isfinite(warp_to(POOL, prof))
    W = np.where(np.isfinite(mhhw), mhhw, 0.0).astype("float32")
    bld = np.isfinite(warp_to(BLD, prof))

    lat = t.f + t.e * (np.arange(prof["height"]) + 0.5)
    px_m2 = (abs(t.a) * 111320.0 * np.cos(np.radians(lat))) * (abs(t.e) * 110950.0)
    px_km2 = float(px_m2.mean()) / 1e6

    both = np.isfinite(pre) & np.isfinite(cur)
    notwater = ~wmask & ~pool
    land = both & notwater & (cur >= W) & (pre >= W)
    land_cur_only = both & notwater & (cur >= W) & (pre < W)  # pre-Sandy says below MHHW
    land_pre_only = both & notwater & (pre >= W) & (cur < W)
    low = land & (cur < 5.0)
    d = (pre - cur).astype("float32")

    res = {
        "tile": tile,
        "geoid_add_m": geoid_add,
        "px_km2": px_km2,
        "tile_km2": round(px_km2 * cud.size, 1),
        "pre_nodata_frac_tile": round(float(np.isnan(pre_raw).mean()), 4),
        "pre_nodata_frac_of_cudem_valid": round(float(np.isnan(pre_raw[np.isfinite(cud)]).mean()), 4),
        "land_km2": round(px_km2 * land.sum(), 2),
        "land_cur_only_km2": round(px_km2 * land_cur_only.sum(), 3),
        "land_pre_only_km2": round(px_km2 * land_pre_only.sum(), 3),
        "flat_frac_pre_in_water_mask": flat_fraction(pre_raw, wmask & np.isfinite(pre_raw)),
        "flat_frac_cudem_in_water_mask": flat_fraction(cud, wmask & np.isfinite(cud)),
        "flat_frac_pre_on_land": flat_fraction(pre_raw, land),
        "flat_frac_cudem_on_land": flat_fraction(cud, land),
        "source_share_on_land": {
            n: round(float((src[land] == c).mean()), 4)
            for c, n in ((1, "NCMP2010"), (2, "CoNED"), (3, "CUDEM"), (4, "NJ10ft"))
        },
        "all_land": stats(d[land]),
        "low_land_lt5m": stats(d[low]),
        "land_outside_buildings": stats(d[land & ~bld]),
        "land_in_building_footprints": stats(d[land & bld]),
        "by_source": {
            n: stats(d[land & (src == c)])
            for c, n in ((1, "NCMP2010"), (2, "CoNED"), (3, "CUDEM"), (4, "NJ10ft"))
        },
    }
    for k in ("all_land", "low_land_lt5m", "land_outside_buildings", "land_in_building_footprints"):
        if res[k].get("n"):
            res[k]["km2"] = round(res[k]["n"] * px_km2, 2)

    # clusters of large change (|d| > 1 m) on a 4x-decimated grid (~14 m)
    k = 4
    dd = d[::k, ::k].copy()
    dd[~land[::k, ::k]] = np.nan
    big = np.abs(np.nan_to_num(dd)) > 1.0
    big = ndimage.binary_opening(big, iterations=1)
    lab, n = ndimage.label(big)
    clusters = []
    if n:
        sizes = ndimage.sum(big, lab, index=np.arange(1, n + 1))
        order = np.argsort(sizes)[::-1][:12]
        for i in order:
            sl = lab == (i + 1)
            r, c = np.nonzero(sl)
            lon = t.c + t.a * (c.mean() * k + 0.5)
            la = t.f + t.e * (r.mean() * k + 0.5)
            clusters.append(
                {
                    "lat": round(float(la), 5),
                    "lon": round(float(lon), 5),
                    "area_km2": round(float(sizes[i]) * px_km2 * k * k, 4),
                    "median_d": round(float(np.nanmedian(dd[sl])), 2),
                }
            )
    res["big_change_clusters"] = clusters

    # power sites
    import json as _j

    shapes, meta = [], []
    west, north = t.c, t.f
    east, south = west + t.a * prof["width"], north + t.e * prof["height"]
    for fp in POWER:
        for ft in _j.load(open(fp))["features"]:
            p = ft["properties"]
            lo, la = p.get("lon"), p.get("lat")
            if lo is None or not (west < lo < east and south < la < north):
                continue
            meta.append((fp.stem.split("_")[0], p.get("name") or "", p.get("operator") or "", lo, la))
            shapes.append((ft["geometry"], len(meta)))
    sites = []
    if shapes:
        ids = rasterize(shapes, out_shape=cud.shape, transform=t, fill=0, dtype="int32", all_touched=True)
        for i, (kind, name, op, lo, la) in enumerate(meta, start=1):
            m = ids == i
            mm = m & both & notwater
            if not mm.any():
                continue
            sites.append(
                {
                    "kind": kind,
                    "name": name,
                    "operator": op,
                    "lon": round(lo, 5),
                    "lat": round(la, 5),
                    "n_px": int(mm.sum()),
                    "cur_median": round(float(np.median(cur[mm])), 2),
                    "pre_median": round(float(np.median(pre[mm])), 2),
                    "d_median": round(float(np.median(d[mm])), 3),
                    "d_p5": round(float(np.percentile(d[mm], 5)), 2),
                    "d_p95": round(float(np.percentile(d[mm], 95)), 2),
                    "cur_src": int(np.bincount(src[mm]).argmax()),
                }
            )
    res["power_sites_n"] = len(sites)
    with open(out / f"{tile}_power_sites.json", "w") as f:
        json.dump(sites, f, indent=1)
    with open(out / f"{tile}_stats.json", "w") as f:
        json.dump(res, f, indent=1)

    # decimated arrays for figures (every 2nd pixel, ~7 m), and a full-res copy is not kept
    s = 2
    np.savez_compressed(
        out / f"{tile}_dec2.npz",
        pre=pre[::s, ::s],
        cur=cur[::s, ::s],
        d=np.where(land, d, np.nan)[::s, ::s],
        land=land[::s, ::s],
        land_cur_only=land_cur_only[::s, ::s],
        land_pre_only=land_pre_only[::s, ::s],
        wmask=wmask[::s, ::s],
        src=src[::s, ::s],
        bld=bld[::s, ::s],
        transform=np.array([t.a * s, t.b, t.c, t.d, t.e * s, t.f]),
    )
    print(json.dumps({k: v for k, v in res.items() if k not in ("big_change_clusters", "by_source")}, indent=1))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], sys.argv[3], float(sys.argv[4]), sys.argv[5])
