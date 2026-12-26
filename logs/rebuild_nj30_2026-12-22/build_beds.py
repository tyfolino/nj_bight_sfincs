"""The rebuilt 3.0 beds (nj30), in their own root; nj3r's bed_rules_nj3r/ is only read (unchanged products are symlinks).

    build_beds.py products <2012|2026> <flat|slope|slope_width> <workers>   lakes, chart range, pass1, r4, r5, r7
    build_beds.py bed25 <2012|2026|lower> <workers>                         the 25 m gate beds
    build_beds.py check <mode>      2012 against the river test's winning products (same rule, so expect 0 px)
    build_beds.py smoke <workers>   2026 on the Union Lake box + a small bed25, under /scratch/tpj8/rebuild_nj30_2026-12-22/smoke
R7 runs on the FINAL bed (final=True) in every mode: the bridge fix is adopted whichever river rule wins.
"""
import importlib.util
import os
import sys
import time
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, os.getcwd())
sp = importlib.util.spec_from_file_location("build_bed_rules", "scripts/build_bed_rules.py")
B = importlib.util.module_from_spec(sp)
sys.modules["build_bed_rules"] = B
sp.loader.exec_module(B)
LIVE = Path("/scratch/tpj8/nj_bight_sfincs_data/bed_rules_nj3r")
SMOKE = Path("/scratch/tpj8/rebuild_nj30_2026-12-22/smoke")
ROOT = Path(os.environ.get("NJ30_BED_ROOT", "/scratch/tpj8/nj_bight_sfincs_data/bed_rules_nj30"))
if ROOT.resolve() == LIVE.resolve():
    raise SystemExit("🔴 the bed root is nj3r's own")
B.OUT = ROOT  # top level, so the pool workers (which re-import this file) see it too; R5_DIR / R7_DIR stay nj3r's (inputs)
INPUTS = ("masks", "base", "datums", "raw", "r5", "r7", "lists")  # shared, read only
REBUILT = ("r3_enc_range", "r6_lakes", "pass1", "r4_continuity", "r5_sections", "r5_profile", "r7_crossings", "vrt_r2")
MODES = ("flat", "slope", "slope_width")
RIVER = LIVE / "products_river_2026-12-22"


def root():
    ROOT.mkdir(parents=True, exist_ok=True)
    for d in INPUTS:
        try:
            (ROOT / d).symlink_to(LIVE / d)
        except FileExistsError:  # a rerun, or the other date's build made it a moment ago (65800120 died here)
            if (ROOT / d).resolve() != (LIVE / d).resolve():
                raise


def products(date, mode, n, box=None):
    root()
    out, src = ROOT / "products" / date, LIVE / "products" / date
    out.mkdir(parents=True, exist_ok=True)
    for p in src.iterdir():
        if not p.name.startswith(REBUILT) and not (out / p.name).exists():
            (out / p.name).symlink_to(p.resolve())
    bad = [p.name for p in out.iterdir() if p.is_symlink() and p.name.startswith(REBUILT)]
    if bad:
        raise SystemExit(f"🔴 these would be written through a link into nj3r's products: {bad}")
    if not (out / "r3_enc_polys.parquet").exists():
        raise SystemExit("🔴 no r3_enc_polys.parquet in the live products")
    B.build_r3_enc_range(out, n, box)
    B.build_r6_lakes(date, out, n, box)
    B.build_pass1(date, out, n, box)
    B.build_r4(date, out, n, box)
    B.build_r5(date, out, n, box, mode=mode)
    B.build_r7(date, out, n, box, final=True)
    miss = [f for f in B.PRODUCT_FILES.values() if not (out / f).exists()]
    if miss:
        raise SystemExit(f"🔴 products {date}: missing {miss}")
    (out / "river_mode.txt").write_text(mode + "\n")


def _diff(job):
    import numpy as np
    import rasterio
    from rasterio.windows import Window

    a, b, rows = job
    n = px = 0
    with rasterio.open(a) as x, rasterio.open(b) as y:
        if x.shape != y.shape or x.transform != y.transform:
            return -1, 0
        for r in rows:
            w = Window(0, r, x.width, min(2048, x.height - r))
            u, v = x.read(1, window=w), y.read(1, window=w)
            n += int((~((u == v) | (np.isnan(u) & np.isnan(v)))).sum())
            px += int(np.isfinite(u).sum())
    return n, px


def check(mode):
    from concurrent.futures import ProcessPoolExecutor

    import rasterio

    d = RIVER / {"slope": "river_slope", "slope_width": "river_width"}.get(mode, "none")
    if not d.exists():
        print(f"[check] no river-test products for mode {mode}: nothing to compare")
        return
    with ProcessPoolExecutor(12) as pool:
        for f in ("r6_lakes.tif", "pass1.tif", "r4_continuity.tif", "r5_sections.tif", "r7_crossings.tif"):
            a, b = ROOT / "products/2012" / f, d / f
            with rasterio.open(a) as ds:
                rows = list(range(0, ds.height, 2048))
            r = list(pool.map(_diff, [(str(a), str(b), rows[i::12]) for i in range(12)]))
            print(f"[check] {f}: {sum(q[0] for q in r):,} px differ of {sum(q[1] for q in r):,}" + (" 🔴 another grid" if r[0][0] < 0 else ""))


if __name__ == "__main__":
    t0, cmd = time.time(), sys.argv[1]
    if cmd == "products":
        if sys.argv[3] not in MODES:
            raise SystemExit(f"🔴 mode {sys.argv[3]!r} is not one of {MODES}")
        products(sys.argv[2], sys.argv[3], int(sys.argv[4]))
    elif cmd == "bed25":
        B.stage_bed25(SimpleNamespace(date=sys.argv[2], workers=int(sys.argv[3])))
    elif cmd == "check":
        check(sys.argv[2])
    elif cmd == "smoke":
        if ROOT != SMOKE:
            raise SystemExit(f"run the smoke with NJ30_BED_ROOT={SMOKE}")
        n, box = int(sys.argv[2]), (491000.0, 4358000.0, 499000.0, 4371000.0)
        products("2026", "slope", n, box)
        T = B.frame_grid(B.RES25)[0]
        c, r = int((box[0] - T.c) / 25), int((T.f - box[3]) / 25)
        B.frame_grid = lambda res: (T * T.translation(c, r), 520, 320)
        B.stage_bed25(SimpleNamespace(date="2026", workers=n))
    else:
        raise SystemExit(__doc__)
    print("done", cmd, *sys.argv[2:], round(time.time() - t0), "s")
