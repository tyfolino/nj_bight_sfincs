"""W1: what the 2026 recipe's lower-only water rule would do to the 2012 bed (read-only; stats + optional overlay).

    python -I logs/final_beds_2026-11-30/w1_water_rule_stats.py [--write <out.tif>] [--workers 8]

The 2026 rule (logs/nj2_bed2026_2026-11-14/split_modern_land_nj2.py, rule 2) is already rasterised as
modern_land_lower_nj2 (the 2015-2024 lidar where it may LOWER) + modern_land_rule_nj2 (class 2 = water, 3 = bridge
corridor). This script reads it on its own 3 m lattice, warps the 2012 FINAL2 merged bed (rotated: rasterio warp goes
through the affine) and the 2012 base survey tiers onto each tile, and counts where min(2012 bed, lidar) would lower the
bed, by variant / source / region / 2012 value. --write writes the CHOSEN variant (V1 below) as an overlay raster.

Variants (all class 2 only; class 3 = bridge corridors is a deck rule, not the water rule):
  V0  every class-2 pixel (the 2026 layer as is)
  V1  V0 outside the 2012 bed's base SURVEY tiers: eHydro (7), riverbeds_v4, usace_nj_2010_v3 (2010 beach/nearshore
      topobathy), coned_sw_raritan — the 2026 recipe re-overlays the eHydro / riverbeds tiers after its lower layer,
      and the 2010 / CoNED surveys are the 2012 bed's date choice (nearest pre-/post-Sandy measured bed)
  V2  V1 and the lidar pixel is TOPOGRAPHIC (not one of the 5 topobathy projects)
  V3  V1 and the 2012 bed >= -0.25 m (could be a water surface, not a sounding)
  V4  V1 inside NHD-mapped water only (water_mask_v4 == 1), i.e. without W's "2012 bed below MHHW" half (marsh)
  V5  V4 and the lidar pixel is TOPOGRAPHIC
--write writes V4 (see README: the recommended variant).
"""
import argparse
import json
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import rasterio
import yaml
from rasterio.warp import Resampling, reproject
from rasterio.windows import Window
from rasterio.windows import transform as wtransform

REPO = Path("/cache/home/tpj8/nj_bight_sfincs")
M = Path("/scratch/tpj8/nj_bight_sfincs_data/elevation_modern_2026/nj2")
LOWER, RULE, SRC = M / "modern_land_lower_nj2.tif", M / "modern_land_rule_nj2.tif", M / "modern_land_2026_source.tif"
B12 = REPO / "experiments/nj2w_bed2012/_subgrid_nj2_2012_final2/subgrid/dep_subgrid_merged.tif"
MHHW = REPO / "data/normal_surface_v4/mhhw_navd88_v4.tif"
WM = REPO / "data/normal_surface_v4/water_mask_v4.tif"
SURVEY = ["ehydro_passaic_v4", "ehydro_hackensack_v4", "ehydro_south_v3", "ehydro_raritan_ak", "ehydro_nj", "ehydro_south",
          "shrewsbury_ehydro_2015", "riverbeds_v4", "usace_nj_2010_v3", "coned_sw_raritan"]
SOURCES = ["usgs_nj_ne6county", "pa_17county", "usgs_de_statewide", "philadelphia", "usace_ncmp_2022", "usgs_ny_se4county",
           "usace_capemay_ac_2020", "usace_nan_2020", "usgs_south_nj_fema", "usgs_south_nj", "usace_ncmp_2017", "nyc_2017",
           "usgs_nw_nj", "usgs_dvrpc_2015"]  # scripts/build_modern_land.py SOURCES (source tif = index + 1)
TOPOBATHY = {5, 7, 8, 11, 12}
HISTV = "V4"
ND = -9999.0
T = 4096
# regions by lon / lat (first match wins)
REG = [("ny_harbour_raritan", -74.40, 40.44, -73.80, 41.0), ("monmouth", -74.20, 40.05, -73.90, 40.44),
       ("barnegat_bay", -74.35, 39.72, -73.90, 40.05), ("lbi_greatbay_brigantine", -74.60, 39.38, -73.90, 39.72),
       ("atlantic_capemay_backbays", -74.97, 38.85, -73.90, 39.38), ("delaware", -76.0, 38.5, -74.97, 41.0)]


def cat_paths():
    cat = yaml.safe_load(open(REPO / "data/data_catalog.yml"))
    return [(k, REPO / "data" / cat[k]["uri"]) for k in SURVEY]


def warp(path, tr, shape, crs, rs=Resampling.nearest):
    out = np.full(shape, np.nan, "float32")
    with rasterio.open(path) as s:
        reproject(rasterio.band(s, 1), out, dst_transform=tr, dst_crs=crs, resampling=rs, src_nodata=s.nodata,
                  dst_nodata=np.nan)
    return out


def work(job):
    r0, c0, h, w, write = job
    win = Window(c0, r0, w, h)
    with rasterio.open(RULE) as s:
        cls = s.read(1, window=win)
        tr, crs = wtransform(win, s.transform), s.crs
    res = dict(r0=r0, c0=c0)
    c2 = cls == 2
    if not c2.any():
        return res, None
    with rasterio.open(LOWER) as s:
        L = s.read(1, window=win)
    with rasterio.open(SRC) as s:
        S = s.read(1, window=win)
    b = warp(B12, tr, (h, w), crs)
    mh = warp(MHHW, tr, (h, w), crs, Resampling.bilinear)
    wm = warp(WM, tr, (h, w), crs) == 1
    surv = np.zeros((h, w), bool)
    for k, p in cat_paths():
        v = warp(p, tr, (h, w), crs)
        with np.errstate(invalid="ignore"):
            surv |= np.isfinite(v) & (v > -1e30) & (v != ND)
    ok = c2 & (L != ND) & np.isfinite(b)
    with np.errstate(invalid="ignore"):
        d = L - b
        low = ok & (d < -0.10)          # would lower the bed by > 10 cm
    topo = ~np.isin(S, list(TOPOBATHY))
    v1 = low & ~surv
    with np.errstate(invalid="ignore"):
        v3 = v1 & (b >= -0.25)
    v2 = v1 & topo
    v4 = v1 & wm
    v5 = v4 & topo
    # lon/lat of pixel centres (coarse: every pixel; cheap enough per tile)
    from pyproj import Transformer
    ti = Transformer.from_crs(crs, 4326, always_xy=True)
    rr, cc = np.nonzero(low)
    xs, ys = rasterio.transform.xy(tr, rr, cc)
    lon, lat = ti.transform(np.asarray(xs), np.asarray(ys))
    reg = np.full(rr.size, "other", object)
    for name, x0, y0, x1, y1 in REG[::-1]:
        reg[(lon >= x0) & (lon < x1) & (lat >= y0) & (lat < y1)] = name
    px = 9.0 / 1e6  # km2 per 3 m pixel
    sel = {"V0": low[rr, cc], "V1": v1[rr, cc], "V2": v2[rr, cc], "V3": v3[rr, cc], "V4": v4[rr, cc],
           "V5": v5[rr, cc]}
    dd, bb, ss, mm = d[rr, cc], b[rr, cc], S[rr, cc], mh[rr, cc]
    rows = []
    for vn, s_ in sel.items():
        if not s_.any():
            continue
        for rg in np.unique(reg[s_]):
            q = s_ & (reg == rg)
            rows.append(dict(v=vn, region=rg, km2=q.sum() * px,
                             km2_topobathy=(q & np.isin(ss, list(TOPOBATHY))).sum() * px,
                             km2_d_gt1=(q & (dd < -1.0)).sum() * px, km2_d_gt2=(q & (dd < -2.0)).sum() * px,
                             km2_b12_ge_m025=(q & (bb >= -0.25)).sum() * px,
                             km2_b12_lt_m1=(q & (bb < -1.0)).sum() * px,
                             km2_b12_below_mhhw=(q & (bb < mm)).sum() * px,
                             sum_d=float(dd[q].sum()), n=int(q.sum())))
    # per-source (V1)
    srcrows = {}
    q = sel[HISTV]
    for sv in np.unique(ss[q]):
        srcrows[int(sv)] = int((q & (ss == sv)).sum())
    res.update(rows=rows, src=srcrows, n_c2=int(c2.sum()), n_low=int(low.sum()), n_surv_low=int((low & surv).sum()))
    # histogram of d and b for V1
    res["hd"] = np.histogram(dd[q], bins=np.arange(-6, 0.01, 0.25))[0].tolist()
    res["hb"] = np.histogram(bb[q], bins=np.arange(-4, 2.01, 0.25))[0].tolist()
    ov = None
    if write:
        ov = np.where(ok & ~surv & wm, L, ND).astype("float32")  # V4 pixels incl. ones that would not lower (min decides)
    return res, ov


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--write", default=None)
    ap.add_argument("--workers", type=int, default=8)
    a = ap.parse_args()
    with rasterio.open(RULE) as s:
        H, W, prof = s.height, s.width, s.profile.copy()
    jobs = [(r, c, min(T, H - r), min(T, W - c), bool(a.write)) for r in range(0, H, T) for c in range(0, W, T)]
    dst = None
    if a.write:
        prof.update(dtype="float32", nodata=ND, compress="deflate", predictor=3, tiled=True, blockxsize=512,
                    blockysize=512, BIGTIFF="YES")
        tmp = Path(a.write).with_suffix(".tmp.tif")
        dst = rasterio.open(tmp, "w", **prof)
    allrows, src, hd, hb = [], {}, None, None
    tot = dict(n_c2=0, n_low=0, n_surv_low=0)
    with ProcessPoolExecutor(a.workers) as ex:
        for res, ov in ex.map(work, jobs):
            if dst is not None and ov is not None:
                dst.write(ov, 1, window=Window(res["c0"], res["r0"], ov.shape[1], ov.shape[0]))
            if "rows" not in res:
                continue
            allrows += res["rows"]
            for k in tot:
                tot[k] += res[k]
            for k, v in res["src"].items():
                src[k] = src.get(k, 0) + v
            hd = np.add(hd, res["hd"]) if hd is not None else np.array(res["hd"])
            hb = np.add(hb, res["hb"]) if hb is not None else np.array(res["hb"])
    if dst is not None:
        dst.close()
        tmp.replace(a.write)
    import pandas as pd
    df = pd.DataFrame(allrows).groupby(["v", "region"]).sum(numeric_only=True)
    df["mean_d"] = df.sum_d / df.n
    out = REPO / "logs/final_beds_2026-11-30/out"
    df.to_csv(out / "w1_water_rule_stats.csv")
    with open(out / "w1_water_rule_stats.txt", "w") as f:
        px = 9e-6
        f.write(f"class-2 pixels {tot['n_c2'] * px:.1f} km2; would lower the final2 2012 bed by > 0.10 m: "
                f"{tot['n_low'] * px:.2f} km2, of which inside a base survey tier (eHydro/riverbeds/2010/CoNED) "
                f"{tot['n_surv_low'] * px:.2f} km2\n\n")
        f.write(df.round(3).to_string() + "\n\n")
        f.write(df.groupby(level=0).sum(numeric_only=True).drop(columns=["mean_d"]).round(3).to_string() + "\n\n")
        f.write(f"{HISTV} by lidar source (km2):\n")
        for k in sorted(src, key=lambda k: -src[k]):
            nm = SOURCES[k - 1] if 0 < k <= len(SOURCES) else f"src{k}"
            f.write(f"  {nm:24s} {'TOPOBATHY' if k in TOPOBATHY else 'topo':9s} {src[k] * px:8.3f}\n")
        f.write(f"\n{HISTV} histogram of lidar - 2012 bed (m, 0.25 bins from -6): " + json.dumps(hd.tolist()) + "\n")
        f.write(f"{HISTV} histogram of the 2012 bed value (m, 0.25 bins from -4): " + json.dumps(hb.tolist()) + "\n")
    print(open(out / "w1_water_rule_stats.txt").read())


if __name__ == "__main__":
    main()
