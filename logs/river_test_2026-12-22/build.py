"""River + lake + bridge fixes: 2012 test products in their own folders; the live products/2012 is only read (unchanged files are symlinks).
usage: build.py smoke <cohansey|union> <workers> | build <workers>
river_slope  : r3_enc_range, r6_lakes, pass1, r4 (shared) + r5 'slope' + r7 on the final bed;  river_width : the shared ones linked + r5 'slope_width' + r7."""
import importlib.util
import os
import sys
import time
from pathlib import Path

sys.path.insert(0, os.getcwd())
sp = importlib.util.spec_from_file_location("build_bed_rules", "scripts/build_bed_rules.py")
B = importlib.util.module_from_spec(sp)
sys.modules["build_bed_rules"] = B
sp.loader.exec_module(B)
LIVE = B.OUT / "products/2012"
SHARED = ("r3_enc_range", "r6_lakes", "pass1", "r4_continuity", "vrt_r2")  # vrt_r2 is WRITTEN by the lake step: never a link
OWN = ("r5_sections", "r5_profile", "r7_crossings")
BOX = {"cohansey": (467000.0, 4352500.0, 484000.0, 4367500.0), "union": (491000.0, 4358000.0, 499000.0, 4371000.0)}  # UTM 18N


def link(src, dst, skip):
    dst.mkdir(parents=True, exist_ok=True)
    for p in src.iterdir():
        if not p.name.startswith(skip) and not (dst / p.name).exists():
            (dst / p.name).symlink_to(p.resolve())


def make(root, n, box=None):
    a, b = root / "river_slope", root / "river_width"
    link(LIVE, a, SHARED + OWN)
    if not (a / "r3_enc_polys.parquet").exists():
        raise SystemExit("no r3_enc_polys.parquet in the live products")
    links = [p.name for p in a.iterdir() if p.is_symlink() and p.name.startswith(SHARED + OWN)]
    assert not links, f"these would be written through a link into the live products: {links}"
    B.build_r3_enc_range(a, n, box)
    B.build_r6_lakes("2012", a, n, box)
    B.build_pass1("2012", a, n, box)
    B.build_r4("2012", a, n, box)
    link(a, b, OWN)
    for d, mode in ((a, "slope"), (b, "slope_width")):
        B.build_r5("2012", d, n, box, mode=mode)
        B.build_r7("2012", d, n, box, final=True)
        assert not any((d / f"{o}.tif").is_symlink() for o in ("r5_sections", "r7_crossings")), d


if __name__ == "__main__":
    t0 = time.time()
    if sys.argv[1] == "smoke":
        make(Path("/scratch/tpj8/river_test_2026-12-22/smoke") / sys.argv[2], int(sys.argv[3]), BOX[sys.argv[2]])
    else:
        make(B.OUT / "products_river_2026-12-22", int(sys.argv[2]))
    print("done", round(time.time() - t0), "s")
