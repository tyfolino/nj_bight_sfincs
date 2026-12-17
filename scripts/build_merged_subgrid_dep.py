"""Merge the per-level subgrid DEMs into one raster that covers EVERY active face.

WHY THIS EXISTS (STATUS 2026-08-29). hydromt writes ``subgrid/dep_subgrid_lev<L>.tif``
only under faces refined to level L, and the floodmap/HWM pipeline downscales onto the
FINEST level's raster alone. On v1.5 that was harmless — every scored mark sat over a
lev3 face (measured: 0 of 69 uncovered). On v3 the finest level is the surf band plus
the low-water pockets, 10% of the grid rectangle, and 51 of 140 in-region HWMs — all on
active, simulated faces — were silently classed "not on this model's grid". The MOTF
extent shared the exposure: a wet coarse face was never painted, so it scored model-dry.

The fix is one raster: lev3 where lev3 has data, else lev2, else lev1, else lev0, all
on the lev3 pixel grid. The four levels share one rotated lattice (pixel ratios exact
powers of two, origins offset by whole lev3 pixels — asserted below), so the fill is an
exact nearest-neighbour upsample, not an interpolation: every output pixel carries a
value hydromt itself computed for the face that covers it.

Run per subgrid dir (the template; hard-link the result into the arms so one inode
serves all four):

    NJ_DOMAIN=v3 python scripts/build_merged_subgrid_dep.py \
        --subgrid-dir experiments/v3/_template_sealed/subgrid

``validate.load_floodmap`` prefers ``dep_subgrid_merged.tif`` when it exists and falls
back to ``dep_subgrid_lev3.tif`` when it does not — so v1.5, where lev3 covers every
mark, keeps scoring bit-for-bit without a rebuild.

``--base-level 2`` (v4, 2026-09-29): write the merged raster on the lev2 lattice instead,
each pixel the MEAN of the 2x2 lev3 pixels it covers (then lev2, lev1, lev0 as above).
v4's 16 px subgrid puts lev3 at 1.56 m — 119,824 x 160,656 px, 77 GB as float32 — and
the scorer holds and de-rotates the whole raster (v3: MaxRSS ~10x the raster), so its
validate was OOM-killed at 400 G. The scores cannot see 1.56 m (MOTF is a 15 m sheet, an
HWM is a 50 m-radius median), and 3.125 m is the pixel v3 is scored on. The SOLVER's
per-face tables are untouched; only the scoring map is coarser. Where a 2x2 block is
partly NaN (lev3 coverage edge) the mean is over its finite pixels, counted and printed.
"""

from __future__ import annotations

import argparse
import math
import sys
import time
from pathlib import Path

import numpy as np
import rasterio
from rasterio.windows import Window

BLOCK = 2048
SPOT_MIN = 20  # fewest spot-checked pixels a finer level WITH data must give


def levels_in(sg: Path) -> tuple[int, ...]:
    """The quadtree levels whose ``dep_subgrid_lev<L>.tif`` is in ``sg``, finest first.

    Discovered, never assumed (2026-12-14): a fixed ``(3, 2, 1, 0)`` silently skipped a
    level-4 (12.5 m) tif, and its strips were filled from coarser levels with no error.
    The levels must run 0..L without a gap, and where the mesh's ``sfincs.nc`` sits
    beside the subgrid dir its ``nr_levels`` must be L + 1 (a stray tif from another
    mesh, or a missing one, refuses here instead of merging into a plausible bed)."""
    import re

    sg = Path(sg)
    levs = sorted(
        int(m.group(1))
        for f in sg.glob("dep_subgrid_lev*.tif")
        if (m := re.fullmatch(r"dep_subgrid_lev(\d+)\.tif", f.name))
    )
    if not levs:
        sys.exit(f"no dep_subgrid_lev*.tif in {sg}")
    if levs != list(range(len(levs))):
        sys.exit(f"{sg}: levels {levs} are not 0..{levs[-1]} without a gap — refusing")
    mesh = sg.parent / "sfincs.nc"
    if mesh.is_file():
        import netCDF4

        with netCDF4.Dataset(mesh) as d:
            n = int(d.getncattr("nr_levels")) if "nr_levels" in d.ncattrs() else None
        if n is not None and n != len(levs):
            sys.exit(
                f"{sg}: {len(levs)} dep tifs (lev0..lev{levs[-1]}) but {mesh} has "
                f"nr_levels = {n} — refusing"
            )
    return tuple(reversed(levs))


def _check_aligned(base, src, lev: int, base_level: int = 3) -> None:
    """The fill below is exact ONLY if the grids nest. Abort loudly if they do not."""
    ratio = 2.0 ** (base_level - lev)
    for k in ("a", "b", "d", "e"):
        got = getattr(src.transform, k)
        want = getattr(base.transform, k) * ratio
        if not math.isclose(got, want, rel_tol=1e-6, abs_tol=1e-6):
            sys.exit(
                f"lev{lev} transform.{k}={got} is not lev{base_level}.{k}*{ratio} — "
                "grids do not nest, refusing to merge"
            )
    if src.crs != base.crs:
        sys.exit(f"lev{lev} CRS {src.crs} != lev{base_level} CRS {base.crs}")


def _finer_offset(base, fine, k: int) -> tuple[int, int]:
    """(row, col) of the base raster's origin in ``fine`` pixels — must be whole, or a
    base pixel does not cover exactly k x k fine pixels and the mean is not exact."""
    inv, x, y = ~fine.transform, base.transform.c, base.transform.f
    col, row = inv.a * x + inv.b * y + inv.c, inv.d * x + inv.e * y + inv.f
    rc, cc = round(row), round(col)
    if not (
        math.isclose(row, rc, abs_tol=1e-3) and math.isclose(col, cc, abs_tol=1e-3)
    ):
        sys.exit(f"base origin at fine pixel ({row}, {col}) is not whole — refusing")
    return rc, cc


def _block_mean(fine, win: Window, k: int, off: tuple[int, int]):
    """Mean of each k x k block of ``fine`` under the base-pixel window ``win``.

    Returns (mean, n_partial): NaN where the whole block is NaN, the mean of the finite
    pixels where only some are (counted — they sit on the fine level's coverage edge).
    """
    h, w = int(win.height), int(win.width)
    r0, c0 = int(win.row_off) * k + off[0], int(win.col_off) * k + off[1]
    # NOT read(boundless=True): on a ROTATED raster rasterio serves that through a
    # warped VRT and returns pixels from the wrong place (v4, 2026-09-29: +8.2 m on the
    # -15.2 m Delaware channel, the whole lev3-covered area). Clip, read, pad by hand.
    a = np.full((h * k, w * k), np.nan, dtype=np.float32)
    rr0, rr1 = max(r0, 0), min(r0 + h * k, fine.height)
    cc0, cc1 = max(c0, 0), min(c0 + w * k, fine.width)
    if rr1 > rr0 and cc1 > cc0:
        a[rr0 - r0 : rr1 - r0, cc0 - c0 : cc1 - c0] = fine.read(
            1, window=Window(cc0, rr0, cc1 - cc0, rr1 - rr0)
        )
    a = a.reshape(h, k, w, k)
    n = np.isfinite(a).sum(axis=(1, 3))
    with np.errstate(invalid="ignore"):
        mean = np.nansum(a, axis=(1, 3)) / n
    mean[n == 0] = np.nan
    return mean.astype(np.float32), int(((n > 0) & (n < k * k)).sum())


def _covered(above: tuple, r: int, c: int) -> bool:
    """Does any finer level (``(src, k, off)``) hold data under base pixel (r, c)?"""
    for src, k, off in above:
        fr, fc = r * k + off[0], c * k + off[1]
        r0, c0 = max(fr, 0), max(fc, 0)
        r1, c1 = min(fr + k, src.height), min(fc + k, src.width)
        if r1 > r0 and c1 > c0:
            if np.isfinite(src.read(1, window=Window(c0, r0, c1 - c0, r1 - r0))).any():
                return True
    return False


def _spot_check(
    merged: Path,
    fine,
    k: int,
    off: tuple[int, int],
    n: int = 4000,
    above: tuple = (),
) -> None:
    """Base pixels whose k x k fine block is fully finite must equal that block's mean,
    read plainly in bounds. Refuse to publish the raster otherwise: the boundless bug
    (see ``_block_mean``) passed a tiny rotated fixture and failed only on the real
    160,656-row raster, so the real raster is what gets checked.

    Half the sample is uniform over the base raster, half is drawn where the fine level
    HAS data (located on a decimated read, which uses the tif's overviews): a level-4
    river band covers ~1 % of the rectangle, and a uniform sample alone would check a
    handful of its pixels, or none (2026-12-14). A fine level with data that yields
    fewer than ``SPOT_MIN`` checks refuses too: "0 of 0 wrong" is not a pass.

    ``above``: ``(src, k, off)`` of every level finer than ``fine``. A pixel where one of
    them has any data carries THAT level's mean, so it is skipped here."""
    rng = np.random.default_rng(0)
    bad = checked = 0
    with rasterio.open(merged) as m:
        rows = list(rng.integers(0, m.height, n // 2))
        cols = list(rng.integers(0, m.width, n // 2))
        dh, dw = max(1, fine.height // 2048), max(1, fine.width // 2048)
        dec = fine.read(
            1, out_shape=(max(1, fine.height // dh), max(1, fine.width // dw))
        )
        dr, dc = np.nonzero(np.isfinite(dec))
        has_data = dr.size > 0
        if has_data:
            sy, sx = fine.height / dec.shape[0], fine.width / dec.shape[1]
            pick = rng.integers(0, dr.size, n - n // 2)
            fr = np.floor((dr[pick] + rng.random(pick.size)) * sy).astype(int)
            fc = np.floor((dc[pick] + rng.random(pick.size)) * sx).astype(int)
            rows += list((fr - off[0]) // k)
            cols += list((fc - off[1]) // k)
        for r, c in zip(rows, cols):
            if not (0 <= r < m.height and 0 <= c < m.width):
                continue
            fr, fc = int(r) * k + off[0], int(c) * k + off[1]
            if fr < 0 or fc < 0 or fr + k > fine.height or fc + k > fine.width:
                continue
            blk = fine.read(1, window=Window(fc, fr, k, k))
            if not np.isfinite(blk).all() or _covered(above, int(r), int(c)):
                continue
            got = m.read(1, window=Window(int(c), int(r), 1, 1))[0, 0]
            checked += 1
            bad += not math.isclose(got, float(blk.mean()), abs_tol=1e-3)
    print(f"spot check vs direct lev reads ({k}x{k} blocks): {bad} of {checked} wrong")
    if bad:
        sys.exit(
            f"{merged}: {bad}/{checked} spot-checked pixels are not their fine "
            "block's mean — refusing to publish it"
        )
    if has_data and checked < SPOT_MIN:
        sys.exit(
            f"{merged}: only {checked} pixels could be spot-checked against a fine "
            f"level that has data (< {SPOT_MIN}) — refusing to publish it"
        )


def build_merged(
    sg: Path,
    out: Path | None = None,
    force: bool = False,
    base_level: int | None = None,
) -> Path:
    """Write ``<sg>/dep_subgrid_merged.tif`` (or ``out``) from ``dep_subgrid_lev*.tif``.

    ``base_level`` — the lattice the output is written on (3 = the finest, as before).
    Levels finer than it are block-MEANED onto it; coarser ones fill by nearest.

    Called by ``scripts/rebuild_subgrid.py`` on every rebuilt subgrid dir, so a
    ``bed-*`` arm can never be staged without the merged raster again (STATUS
    2026-09-08: one was, scored on the lev3-only bed, and every guard passed).
    """
    if (
        base_level is None
    ):  # the domain's scoring lattice (Domain.merged_dep_base_level)
        from nj_sfincs import domain as _domain

        base_level = _domain.active().merged_dep_base_level
    sg = Path(sg)
    out = Path(out) if out else sg / "dep_subgrid_merged.tif"
    if out.exists() and not force:
        sys.exit(f"{out} exists — pass --force to rebuild it")

    levels = levels_in(sg)  # finest first
    if base_level not in levels:
        sys.exit(f"base level {base_level} not in {levels}")
    srcs = {lev: rasterio.open(sg / f"dep_subgrid_lev{lev}.tif") for lev in levels}
    base = srcs[base_level]
    finer = [lev for lev in levels if lev > base_level]  # finest first
    coarser = [lev for lev in levels if lev < base_level]
    for lev in finer + coarser:
        _check_aligned(base, srcs[lev], lev, base_level)
    fine_off = {
        lev: _finer_offset(base, srcs[lev], 2 ** (lev - base_level)) for lev in finer
    }
    partial = {lev: 0 for lev in finer}

    prof = base.profile.copy()
    prof.update(
        compress="deflate",
        predictor=3,
        tiled=True,
        blockxsize=512,
        blockysize=512,
        bigtiff="IF_SAFER",
        nodata=np.nan,
    )
    inv = {lev: ~srcs[lev].transform for lev in coarser}
    T = base.transform
    ny, nx = base.height, base.width
    filled = {lev: 0 for lev in levels if lev != base_level}
    t0 = time.time()

    # Atomic-ish: write to a sibling and rename, so a killed build never leaves a
    # plausible-looking stub that load_floodmap would trust (the truncated-cache lesson).
    tmp = out.with_name(f".{out.name}.partial.tif")
    with rasterio.open(tmp, "w", **prof) as dst:
        for r0 in range(0, ny, BLOCK):
            for c0 in range(0, nx, BLOCK):
                h, w = min(BLOCK, ny - r0), min(BLOCK, nx - c0)
                win = Window(c0, r0, w, h)
                a = None
                for lev in finer:  # finest data first, meaned onto the base lattice
                    k = 2 ** (lev - base_level)
                    m, npart = _block_mean(srcs[lev], win, k, fine_off[lev])
                    partial[lev] += npart
                    if a is None:
                        a = m
                    else:
                        take = ~np.isfinite(a) & np.isfinite(m)
                        a[take] = m[take]
                    filled[lev] += int(np.isfinite(m).sum())
                b = base.read(1, window=win)
                if a is None:
                    a = b
                else:
                    take = ~np.isfinite(a) & np.isfinite(b)
                    a[take] = b[take]
                nan = ~np.isfinite(a)
                if nan.any():
                    rr, cc = np.nonzero(nan)
                    # pixel-CENTRE map coords of the holes, via the base affine
                    col, row = cc + c0 + 0.5, rr + r0 + 0.5
                    X = T.c + T.a * col + T.b * row
                    Y = T.f + T.d * col + T.e * row
                    for lev in coarser:
                        need = ~np.isfinite(a[rr, cc])
                        if not need.any():
                            break
                        fc = inv[lev].a * X + inv[lev].b * Y + inv[lev].c
                        fr = inv[lev].d * X + inv[lev].e * Y + inv[lev].f
                        sc, sr = np.floor(fc).astype(int), np.floor(fr).astype(int)
                        ok = (
                            need
                            & (sr >= 0)
                            & (sr < srcs[lev].height)
                            & (sc >= 0)
                            & (sc < srcs[lev].width)
                        )
                        if not ok.any():
                            continue
                        swin = Window(
                            sc[ok].min(),
                            sr[ok].min(),
                            sc[ok].max() - sc[ok].min() + 1,
                            sr[ok].max() - sr[ok].min() + 1,
                        )
                        s = srcs[lev].read(1, window=swin)
                        v = s[sr[ok] - sr[ok].min(), sc[ok] - sc[ok].min()]
                        good = np.isfinite(v)
                        idx = np.nonzero(ok)[0][good]
                        a[rr[idx], cc[idx]] = v[good]
                        filled[lev] += int(good.sum())
                dst.write(a, 1, window=win)
            got = "/".join(f"{filled[lev]:,}" for lev in sorted(filled, reverse=True))
            print(
                f"  row {r0 + h}/{ny}  base lev{base_level}; filled lev"
                f"{'/'.join(str(v) for v in sorted(filled, reverse=True))} = {got}"
                + (f"; partial fine blocks {partial}" if finer else "")
                + f"  {time.time() - t0:.0f}s",
                flush=True,
            )
    for lev in finer:
        above = tuple(
            (srcs[f], 2 ** (f - base_level), fine_off[f]) for f in finer if f > lev
        )
        _spot_check(tmp, srcs[lev], 2 ** (lev - base_level), fine_off[lev], above=above)
    tmp.replace(out)

    # The downscale pipeline opens the dep by OVERVIEW level ("Cannot open overview
    # level 0" without them), so overviews are part of the product, not a nicety.
    # Same ladder as hydromt puts on the per-level tifs.
    from rasterio.enums import Resampling

    with rasterio.Env(COMPRESS_OVERVIEW="DEFLATE", PREDICTOR_OVERVIEW="3"):
        with rasterio.open(out, "r+") as r:
            ladder = (2, 4, 8, 16, 32, 64, 128, 254)
            ladder = [f for f in ladder if max(r.width, r.height) // f >= 2]
            r.build_overviews(ladder, Resampling.average)
    print(f"overviews built ({time.time() - t0:.0f}s)")

    with rasterio.open(out) as r:
        a = r.read(1, out_shape=(r.height // 16, r.width // 16))
    print(
        f"wrote {out} ({out.stat().st_size / 1e9:.2f} GB); "
        f"finite fraction at 16x: {np.isfinite(a).mean():.3f}"
    )
    for s in srcs.values():
        s.close()
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--subgrid-dir", required=True, type=Path)
    ap.add_argument(
        "--out",
        type=Path,
        default=None,
        help="default: <subgrid-dir>/dep_subgrid_merged.tif",
    )
    ap.add_argument(
        "--force", action="store_true", help="overwrite an existing merged raster"
    )
    ap.add_argument(
        "--base-level",
        type=int,
        default=None,
        help="lattice of the output, one of the levels found in --subgrid-dir "
        "(default: Domain.merged_dep_base_level; v4 on: 2 = 3.125 m, every finer "
        "level block-meaned onto it)",
    )
    args = ap.parse_args()
    build_merged(args.subgrid_dir, args.out, args.force, args.base_level)


if __name__ == "__main__":
    main()
