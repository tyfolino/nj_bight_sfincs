"""FEMA MOTF extent score for Model 2.0.1 (2012 bed) on NORMALLY-DRY NJ land, both rain arms.

    NJ_DOMAIN=nj2w_bed2012 python reports/agu_2026-12/scores/motf_dry.py [rainon|rainoff ...]

Low-memory path (no full de-rotation): the model's north-up peak-depth raster is the gallery
tif ``experiments/nj2w_bed2012/floodmaps/<arm>_hmax_lev3.tif`` (written by the same
``validate.evaluate`` that wrote the metrics row: de-rotated, deep ocean dropped), and the
rotated subgrid bed is nearest-warped onto that grid strip by strip through its affine
(``gallery.Rasters``; CLAUDE.md §5). The gather at MOTF pixel centres is ``motf_metrics``'s
(copied here, not imported, so a parallel edit of the scorer cannot move this number).

Self-check: the "all land > 0 m" CSI / POD / FAR must reproduce the metrics.csv row.
Then the same counts on normally-dry land, two definitions:

* ``dry_rule`` — the project's one rule, ``normal_surface.normally_dry`` (CLAUDE.md §6):
  NOT mapped water (NHD area / lake), NOT a lake pool, ground >= MHHW where MHHW is defined,
  ground >= 0 m NAVD88 where it is not.
* ``dry_mhhw`` — ground >= MHHW only (MHHW gaps -> 0.6 m), the a4 audit's definition
  (``logs/paper_audit_fable_2026-11-30/a4_validation/a5_csi_normally_dry.py``), for
  comparison with its 1.1.0 numbers.

Ground = the scoring bed (subgrid DEM, 3.125 m) at the MOTF pixel centre, as in the scorer.
Writes ``motf_<tag>.json`` and ``motf_class_<tag>.tif`` (uint8 on the 15 m MOTF lattice:
1 hit, 2 miss, 3 false alarm, 4 both dry on scored land, +10 where that land is normally
WET under ``dry_rule``; not scored: 0 no data, 5 water / bed <= 0 m, 6 land outside the model,
7 land the sheet cannot judge) beside this script. Read-only everywhere else.
"""

import json
import os
import sys
import time
from pathlib import Path

os.environ.setdefault("NJ_DOMAIN", "nj2w_bed2012")

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import rasterio  # noqa: E402

import nj_sfincs  # noqa: E402,F401  (pyproj first)
from nj_sfincs import gallery as G  # noqa: E402
from nj_sfincs import normal_surface as NS  # noqa: E402
from nj_sfincs.config import DATA  # noqa: E402
from nj_sfincs.validate import DEPTH_MIN, simulated_mask  # noqa: E402
from nj_sfincs.validate.metrics import motf_exclude_mask, motf_path  # noqa: E402

HERE = Path(__file__).resolve().parent
DOMAIN = os.environ["NJ_DOMAIN"]
ROOT = G.ROOT
ARMS = {
    "rainon": "p4-premier+struct-cohansey-checkvalve+weir-dikes-levees+weir-seabright",
    "rainoff": "p4-premier+rain-off+struct-cohansey-checkvalve+weir-dikes-levees+weir-seabright",
}
T0 = time.time()


def log(*a):
    import resource

    rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1e6
    print(f"[{time.time() - T0:7.1f}s maxrss {rss:5.1f} G]", *a, flush=True)


def scores(motf_wet, mod_wet, m, km2):
    nh = int((motf_wet & mod_wet & m).sum())
    nm = int((motf_wet & ~mod_wet & m).sum())
    nf = int((~motf_wet & mod_wet & m).sum())
    nd = int((~motf_wet & ~mod_wet & m).sum())
    return {
        "csi": nh / (nh + nm + nf),
        "pod": nh / (nh + nm),
        "far": nf / (nh + nf),
        "hit_km2": nh * km2,
        "miss_km2": nm * km2,
        "fa_km2": nf * km2,
        "both_dry_km2": nd * km2,
        "scored_km2": int(m.sum()) * km2,
    }


def run(tag):
    arm = ARMS[tag]
    rd = ROOT / "experiments" / DOMAIN / arm
    tif = G.gallery_tif(DOMAIN, arm)
    fresh = G.gallery_tif_fresh(rd, tif)
    log(tag, arm, "gallery tif", tif, "fresh", fresh)
    if not fresh:
        raise SystemExit("gallery tif not fresh: refusing")
    row = pd.read_csv(ROOT / "experiments" / DOMAIN / "metrics.csv", index_col=0).loc[
        arm
    ]
    R = G.Rasters(rd, tif)
    with rasterio.open(str(motf_path(DATA))) as r:
        motf, mtf, m_nd, mcrs = r.read(1), r.transform, r.nodata, r.crs
    mh, mw = motf.shape
    Xc = mtf.c + (np.arange(mw) + 0.5) * mtf.a
    Yc = mtf.f + (np.arange(mh) + 0.5) * mtf.e
    T = R.T
    H, W = R.shape
    mc = np.clip(((Xc - T.c) / T.a).astype(int), 0, W - 1)
    mr = np.clip(((Yc - T.f) / T.e).astype(int), 0, H - 1)
    dep_at = np.empty(motf.shape, "float32")
    h_at = np.empty(motf.shape, "float32")
    c_lo, c_hi = int(mc.min()), int(mc.max()) + 1
    for i0 in range(0, mh, 256):
        rr = mr[i0 : i0 + 256]
        a, b = int(rr.min()), int(rr.max()) + 1
        ix = np.ix_(rr - a, mc - c_lo)
        h_at[i0 : i0 + 256] = R.hmax(a, b, c_lo, c_hi)[ix]
        dep_at[i0 : i0 + 256] = R.dep(a, b, c_lo, c_hi)[ix]
    R.close()
    log("gathered")
    km2 = abs(mtf.a * mtf.e) / 1e6
    motf_wet = motf == 1
    mod_wet = (h_at >= DEPTH_MIN) & np.isfinite(h_at)
    footprint = (motf != m_nd) & (dep_at > 0.0)
    sim = simulated_mask(rd, motf.shape, mtf)
    excl = motf_exclude_mask(motf.shape, mtf)
    land_in = footprint & sim
    km2_excl = float(int((land_in & excl).sum()) * km2)
    land_in &= ~excl
    # background codes for the map (not scored): 5 water / bed <= 0, 6 land outside the
    # model, 7 land the sheet cannot judge (non-NJ validity raster + exclude boxes)
    bg = np.zeros(motf.shape, "uint8")
    bg[(motf != m_nd) & ~(dep_at > 0.0) & np.isfinite(dep_at)] = 5
    bg[footprint & ~sim] = 6
    bg[footprint & sim & excl] = 7
    del footprint, excl
    log("masks")

    out = {
        "arm": arm,
        "domain": DOMAIN,
        "run_dir": str(rd.relative_to(ROOT)),
        "hmax_raster": str(tif.relative_to(ROOT)),
        "motf_raster": str(motf_path(DATA)),
        "model_wet_rule": f"peak depth >= {DEPTH_MIN} m on the native 3.125 m floodmap",
        "motf_wet_rule": "MOTF pixel == 1 (any depth)",
        "lattice": "MOTF 15 m, model sampled at the pixel centre (nearest)",
        "km2_excluded_boxes": km2_excl,
        "row": {
            k: float(row[k])
            for k in ("motf_csi", "motf_pod", "motf_far", "motf_km2_excluded_boxes")
        },
    }
    allland = scores(motf_wet, mod_wet, land_in, km2)
    out["all_land_gt0"] = allland
    ok = all(
        abs(allland[k] - out["row"][f"motf_{k}"]) < 5e-4 for k in ("csi", "pod", "far")
    )
    out["selfcheck"] = {
        "ok_3dp": bool(ok),
        "d_csi": allland["csi"] - out["row"]["motf_csi"],
        "d_pod": allland["pod"] - out["row"]["motf_pod"],
        "d_far": allland["far"] - out["row"]["motf_far"],
        "d_km2_excluded": km2_excl - out["row"]["motf_km2_excluded_boxes"],
    }
    log("all land", allland, "selfcheck", out["selfcheck"])

    # ---- normally-dry land ------------------------------------------------------
    idx = np.flatnonzero(land_in.ravel())
    rows, cols = np.divmod(idx, mw)
    x = (mtf.c + (cols + 0.5) * mtf.a).astype("float64")
    y = (mtf.f + (rows + 0.5) * mtf.e).astype("float64")
    del rows, cols
    g = dep_at.ravel()[idx].astype("float64")
    wet_rule = NS.normally_wet(x, y, g, DOMAIN)
    mh_ = NS.sample_raster(NS.mhhw_path(DOMAIN), x, y)
    out["mhhw_finite_frac_on_scored_land"] = float(np.isfinite(mh_).mean())
    mh0 = np.where(np.isfinite(mh_), mh_, 0.6)
    del x, y
    log("normal surface sampled", idx.size)

    mw_ = motf_wet.ravel()[idx]
    dw_ = mod_wet.ravel()[idx]
    ones = np.ones(idx.size, bool)
    out["dry_rule"] = scores(mw_, dw_, ~wet_rule, km2)
    out["dry_rule"]["definition"] = (
        "nj_sfincs.normal_surface.normally_dry: not NHD mapped water, not a lake pool, "
        "ground >= MHHW (VDatum, data/normal_surface_v4) where defined, else ground >= 0"
    )
    out["wet_part_rule"] = scores(mw_, dw_, wet_rule, km2)
    out["dry_mhhw"] = scores(mw_, dw_, g >= mh0, km2)
    out["dry_mhhw"]["definition"] = (
        "ground >= MHHW (gaps 0.6 m) — the a4 audit's a5 rule"
    )
    for off in (0.3,):
        out[f"dry_mhhw_plus{off:.1f}"] = scores(mw_, dw_, g >= mh0 + off, km2)
    out["check_partition"] = (
        abs(
            out["dry_rule"]["scored_km2"]
            + out["wet_part_rule"]["scored_km2"]
            - scores(mw_, dw_, ones, km2)["scored_km2"]
        )
        < 1e-6
    )
    # model wet threshold sensitivity on normally-dry land
    hv = h_at.ravel()[idx]
    for thr in (0.05,):
        w2 = np.isfinite(hv) & (hv >= thr)
        out[f"dry_rule_wet{thr:.2f}"] = scores(mw_, w2, ~wet_rule, km2)
    log("dry_rule", out["dry_rule"])
    log("dry_mhhw", out["dry_mhhw"])

    # ---- class raster -----------------------------------------------------------
    cls = bg.ravel()
    del bg
    c = np.where(mw_ & dw_, 1, np.where(mw_ & ~dw_, 2, np.where(~mw_ & dw_, 3, 4)))
    cls[idx] = (c + np.where(wet_rule, 10, 0)).astype("uint8")
    cls = cls.reshape(motf.shape)
    prof = dict(
        driver="GTiff",
        height=mh,
        width=mw,
        count=1,
        dtype="uint8",
        crs=mcrs,
        transform=mtf,
        nodata=0,
        compress="deflate",
        predictor=2,
        tiled=True,
        blockxsize=512,
        blockysize=512,
    )
    fn = HERE / f"motf_class_{tag}.tif"
    tmp = HERE / f".motf_class_{tag}.partial.{os.getpid()}.tif"
    with rasterio.open(tmp, "w", **prof) as dst:
        dst.write(cls, 1)
        dst.update_tags(
            classes="scored: 1 hit,2 miss,3 false alarm,4 both dry; +10 = normally "
            "wet (normal_surface.normally_wet); not scored: 0 no data, 5 water "
            "(bed <= 0), 6 outside the model, 7 sheet cannot judge (non-NJ/boxes)",
            arm=arm,
        )
    os.replace(tmp, fn)
    out["class_raster"] = str(fn.relative_to(ROOT))
    (HERE / f"motf_{tag}.json").write_text(json.dumps(out, indent=1))
    log("wrote", fn)


if __name__ == "__main__":
    for t in sys.argv[1:] or list(ARMS):
        run(t)
