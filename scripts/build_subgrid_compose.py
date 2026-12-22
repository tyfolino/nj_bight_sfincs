#!/usr/bin/env python3
"""Subgrid tables for a rule-built bed (nj3r, Step 2 / S3): ``nj_sfincs/subgrid_compose.py``
driven on a frozen ``sfincs.nc``.

    python scripts/build_subgrid_compose.py --mesh <dir with sfincs.nc> --date 2026 \\
        --dst <out dir> --work-dir <checkpoint dir> --workers 16 [--box x0 y0 x1 y1]

Writes into ``--dst``: a COPY of ``sfincs.nc`` (+ ``sfincs.inp`` if the mesh dir has one),
``sfincs_subgrid.nc`` (the tables, written as hydromt's ``quadtree_subgrid.write`` does),
``subgrid/{dep,manning,src}_subgrid_lev<L>.tif`` (src = the winning rule source id per
pixel, uint8; ids in ``nj_sfincs/bedrules.py`` SOURCES), ``subgrid/dep_subgrid_merged.tif``
(``--merged-base-level``, nj3r = 2, i.e. 3.125 m) and ``provenance.json`` (sources, settings,
timings, per-level source shares, peak memory). The bed is the composer's
(``build_bed_rules.base_on`` + ``bedrules.compose_products``) on each block's rotated lattice; no
data catalog, no hydromt merge. ``--box`` (EPSG:32618) builds only the blocks meeting it (a
smoke run). ``--tables-only`` skips every tif (~40 GB on nj3r): enough to solve, not to
downscale a flood map (test meshes, logs/mesh_buffer_2026-12-22/). RESUME: the same command
again (checkpoints in ``--work-dir`` are reused when its ``manifest.json`` matches; ``--fresh`` discards them).

Run through an allocation (``srun --jobid … -n 1 -c 16``), never on the VS Code node.
Campaign log: ``logs/s3_subgrid_2026-12-20/README.md``.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
import threading
import time
from datetime import datetime
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "scripts"))

import nj_sfincs  # noqa: E402,F401  (pyproj before hydromt)
from nj_sfincs import subgrid_compose as sc  # noqa: E402
from nj_sfincs import subgrid_parallel as sp  # noqa: E402


class MemSampler:
    """Peak summed RSS of this process + all its children, sampled every ``dt`` s."""

    def __init__(self, dt: float = 5.0):
        import psutil

        self.p, self.dt, self.peak, self.peak_at = psutil.Process(), dt, 0.0, None
        self._stop = threading.Event()
        self.t = threading.Thread(target=self._run, daemon=True)

    def _run(self):
        import psutil

        while not self._stop.is_set():
            tot = 0
            try:
                for q in [self.p, *self.p.children(recursive=True)]:
                    try:
                        tot += q.memory_info().rss
                    except psutil.Error:
                        pass
            except psutil.Error:
                pass
            if tot / 1e9 > self.peak:
                self.peak, self.peak_at = tot / 1e9, time.strftime("%H:%M:%S")
            self._stop.wait(self.dt)

    def __enter__(self):
        self.t.start()
        return self

    def __exit__(self, *a):
        self._stop.set()
        self.t.join()


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--mesh", required=True, help="dir holding the frozen sfincs.nc")
    ap.add_argument("--date", required=True, choices=("2012", "2026"))
    ap.add_argument("--pdir", help="products dir (default bed_rules_nj3r/products/<date>)")
    ap.add_argument("--dst", required=True)
    ap.add_argument("--work-dir", required=True)
    ap.add_argument("--workers", type=int, default=None)
    ap.add_argument("--box", type=float, nargs=4, metavar=("X0", "Y0", "X1", "Y1"))
    ap.add_argument("--nr-subgrid-pixels", type=int, default=16, help="nj2 / nj3 / nj3r: 16")
    ap.add_argument("--nr-levels", type=int, default=10, help="table levels (hydromt default 10 = every premier)")
    ap.add_argument("--merged-base-level", type=int, default=2, help="nj3r: 2 (3.125 m)")
    ap.add_argument("--no-merged", action="store_true")
    ap.add_argument("--tables-only", action="store_true", help="sfincs_subgrid.nc only, no tifs (implies --no-merged)")
    ap.add_argument("--heavy-cap", type=int, default=None)
    ap.add_argument("--gdal-cachemax", type=int, default=512)
    ap.add_argument("--tif-threads", type=int, default=4)
    ap.add_argument("--fresh", action="store_true")
    ap.add_argument("--keep-work", action="store_true")
    args = ap.parse_args(argv)

    t0 = time.time()
    mesh, dst, work = Path(args.mesh), Path(args.dst), Path(args.work_dir)
    if "products" in dst.resolve().parts:
        raise SystemExit("--dst inside a products dir: refused")
    workers = args.workers or int(os.environ.get("SLURM_CPUS_PER_TASK", "0") or len(os.sched_getaffinity(0)))
    dst.mkdir(parents=True, exist_ok=True)
    for f in ("sfincs.nc", "sfincs.inp"):  # COPIES: hydromt truncates in place on write
        s, d = mesh / f, dst / f
        if s.exists() and not (d.exists() and d.stat().st_size == s.stat().st_size):
            shutil.copy2(s, d)
    if not (dst / "sfincs.inp").exists():  # a bare mesh dir (a mesh build writes only sfincs.nc)
        (dst / "sfincs.inp").write_text("epsg                 = 32618\nqtrfile              = sfincs.nc\n")
    if args.fresh and work.exists():
        shutil.rmtree(work)

    cs = sc.rule_sources(args.date, args.pdir)
    tifs = not args.tables_only
    params = sp.BuildParams(nr_levels=args.nr_levels, nr_subgrid_pixels=args.nr_subgrid_pixels,
                            write_dep_tif=tifs, write_man_tif=tifs)  # fmt: skip
    print(f"[build_subgrid_compose] {args.date} bed on {mesh}/sfincs.nc -> {dst} ({workers} workers)", flush=True)
    print(f"    base tiers: {cs.base_tiers}\n    products: {sorted(cs.product_files)}\n    R9: {cs.manning_tif}",
          flush=True)  # fmt: skip
    b = sc.ComposedSubgridBuilder(dst, cs, params, work, box=args.box, workers=workers,
                                  gdal_cachemax_mb=args.gdal_cachemax, tif_threads=args.tif_threads,
                                  heavy_cap=args.heavy_cap)  # fmt: skip
    with MemSampler() as mem:
        t = time.time()
        sf = b.open_model()
        nf = sf.quadtree_grid.data.sizes.get("mesh2d_nFaces")
        print(f"    grid read: {nf} faces in {time.time() - t:.0f}s", flush=True)
        t1 = time.time()
        arr = b.build(sf)
        print(f"    blocks done in {time.time() - t1:.0f}s {b.timings}", flush=True)
        (dst / "subgrid").mkdir(exist_ok=True)
        for f in (work / "subgrid").glob("*_subgrid_lev*.tif"):
            out = dst / "subgrid" / f.name
            out.unlink(missing_ok=True)
            try:
                os.link(f, out)
            except OSError:
                shutil.copy2(f, out)
        t2 = time.time()
        ds = b.dataset(arr)
        tmp = dst / ".sfincs_subgrid.nc.partial"
        ds.to_netcdf(tmp)  # = hydromt SfincsQuadtreeSubgridTable.write
        tmp.replace(dst / "sfincs_subgrid.nc")
        print(f"    sfincs_subgrid.nc written in {time.time() - t2:.0f}s", flush=True)
        del sf, arr, ds
        merged_s = None
        if tifs and not args.no_merged:
            t3 = time.time()
            (dst / "subgrid" / "dep_subgrid_merged.tif").unlink(missing_ok=True)
            sp.build_merged_parallel(dst / "subgrid", workers=workers, base_level=args.merged_base_level,
                                     threads=args.tif_threads)  # fmt: skip
            merged_s = round(time.time() - t3)
    prov = {
        "built": datetime.now().isoformat(timespec="seconds"),
        "builder": "nj_sfincs.subgrid_compose (scripts/build_subgrid_compose.py)",
        "mesh": str(mesh / "sfincs.nc"),
        "date": args.date,
        "box": args.box,
        "workers": workers,
        "host": os.uname().nodename,
        "job": os.environ.get("SLURM_JOB_ID"),
        "params": params.as_dict(),
        "sources": json.loads(json.dumps(cs.__dict__)),
        "timings": b.timings,
        "merged_s": merged_s,
        "tifs": {str(k): v for k, v in b.tif_results.items()},
        "src_pixel_counts": {str(k): v for k, v in b.src_results.items()},
        "src_shares": {str(k): v for k, v in sc.source_shares(b.src_results).items()},
        "peak_rss_all_processes_gb": round(mem.peak, 1),
        "peak_at": mem.peak_at,
        "block_stats": sp.summarize_stats(b.stats),
        "seconds": round(time.time() - t0),
    }
    (dst / "provenance.json").write_text(json.dumps(prov, indent=1))
    print(json.dumps({k: prov[k] for k in ("timings", "merged_s", "src_shares", "peak_rss_all_processes_gb",
                                           "seconds")}, indent=1))  # fmt: skip
    if args.keep_work:
        (work / "block_stats.json").write_text(json.dumps(b.stats))
    else:
        b.cleanup()
    print(f"[build_subgrid_compose] DONE {dst} in {time.time() - t0:.0f}s", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
