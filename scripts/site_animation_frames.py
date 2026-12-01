"""Hourly frames of Sandy's flood (2012 bed) for the v2 site's play / slider animation.

    NJ_DOMAIN=nj2w_bed2012 PYTHONPATH=$PWD python scripts/site_animation_frames.py [--px 60] [--stride 2]

Heavy (reads 73 x 5.2 M face values + ~30 M bed pixels): run on a compute node.

WHAT A FRAME IS -- the static map's rule, hour by hour (CLAUDE.md §6): flood depth = water above the PIXEL ground
(the subgrid bed nearest-warped onto the north-up floodmap lattice, ``gallery.Rasters.dep`` -- never face
zb / z_zmin), on NORMALLY-DRY land only, >= DEPTH_MIN, inside the simulated mask. The candidate pixels are those of
``build_site_v2.py depth``'s ``depth_cm.tif`` for ``sandy-2012`` (already screened: simulated, normally dry,
>= DEPTH_MIN at the PEAK). An hourly snapshot can only be wet where the peak is (zs(t) <= zsmax), so nothing is
lost by starting there. Each pixel is located once in the quadtree mesh (xugrid celltree, the same point location
as ``validate.core._hmax_block_locate``); a frame is then a gather ``zs[t, face] - ground``.

Display: the lattice is sampled every ``--stride`` pixels (2 -> 6.25 m), aggregated to a north-up UTM grid of
``--px`` m exactly as ``build_site_v2.py``'s tiles aggregate (a cell is coloured when >= FRAC_MIN of its samples
are wet; its class = the mean depth of the wet samples, BINS_M edges, DEPTH_COLOURS), then nearest-warped to one
EPSG:3857 PNG per hour for a Leaflet ``imageOverlay`` (palette, index 0 transparent).

FADED (user 12-01, = the static storm maps): a sample whose water LEVEL zs(t) (or its peak, for the reference)
stands above ``SITE.SEA_REACH_M`` is river / rain water the sea could not have reached; a cell whose faded share
exceeds its sea share is drawn in class 6, ``SITE.FADED_COLOURS[0]`` (flat: a 60 m hatch would read as noise).

Times: SFINCS tref = 2012-10-28 00:00 UTC; the labels are EDT (UTC-4, Sandy came ashore 29 Oct ~20:00 EDT).
Sanity check (printed + in the manifest): the cells wet in ANY frame vs the cells wet at the peak (depth_cm) at
the same resolution; hourly snapshots miss crests between hours, so the ratio sits a little below 1.

Out: /scratch/tpj8/site_v2_work/anim/frame_NNN.png + manifest.json; contact sheets in
logs/site_v2_2026-12-01/anim_check/.
"""

import argparse
import json
import math
import os
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(
    0, str(Path(__file__).resolve().parent)
)  # build_site_v2 BESIDE this file (a job snapshot)

import build_site_v2 as SITE  # noqa: E402  (the site's classes / colours / paths: one source)

import nj_sfincs  # noqa: E402,F401  (pyproj before hydromt)

OUT = SITE.WORK / "anim"
CHECK = ROOT / "logs/site_v2_2026-12-01/anim_check"
SID = "sandy-2012"
TREF = np.datetime64("2012-10-28T00:00:00")
EDT = np.timedelta64(-4, "h")
SHEETS_EDT = ["2012-10-29T12:00", "2012-10-29T21:00", "2012-10-30T12:00"]
T0 = time.time()


def log(*a):
    import resource

    rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1e6
    print(f"[{time.time() - T0:7.1f}s {rss:5.1f} G]", *a, flush=True)


def candidates(stride):
    """(x, y, ground, peak depth) of every stride-th lattice pixel wet at the peak (depth_cm > 0), + lattice."""
    import rasterio
    from rasterio.windows import Window

    from nj_sfincs import gallery as G

    s = next(r for r in SITE.SCENARIOS if r["id"] == SID)
    tif, rd = SITE.src_paths(s)
    R = G.Rasters(rd, tif)
    src = rasterio.open(SITE.WORK / SID / "depth_cm.tif")
    T, (H, W) = src.transform, src.shape
    assert T == R.T and (H, W) == R.shape, "depth_cm.tif is not on the floodmap lattice"
    assert abs(T.b) < 1e-9 and abs(T.d) < 1e-9
    xs, ys, gs, hs = [], [], [], []
    STRIP = 2048  # a multiple of stride
    for r0 in range(0, H, STRIP):
        r1 = min(H, r0 + STRIP)
        cm = src.read(1, window=Window(0, r0, W, r1 - r0))[::stride, ::stride] & (
            SITE.FADED_BIT - 1
        )
        rr, cc = np.nonzero(cm)
        if rr.size == 0:
            continue
        rows, cols = r0 + rr * stride, cc * stride
        c0, c1 = int(cols.min()), int(cols.max()) + 1
        g = R.dep(r0, r1, c0, c1)
        gv = g[rows - r0, cols - c0]
        x, y = T * (cols + 0.5, rows + 0.5)
        xs.append(x)
        ys.append(y)
        gs.append(gv.astype("float32"))
        hs.append((cm[rr, cc] / 100.0).astype("float32"))
        if (r0 // STRIP) % 5 == 0:
            log(f"  rows {r0}/{H}: {sum(a.size for a in xs):,} candidates")
    src.close()
    R.close()
    return (
        np.concatenate(xs),
        np.concatenate(ys),
        np.concatenate(gs),
        np.concatenate(hs),
        T,
        (H, W),
        rd,
    )


def cell_grid(T, shape, stride, px, x, y):
    """UTM cell index of each candidate + per-cell sample counts of the strided lattice."""
    H, W = shape
    xmin, xmax = float(x.min()) - 2 * px, float(x.max()) + 2 * px
    ymin, ymax = float(y.min()) - 2 * px, float(y.max()) + 2 * px
    gx0 = math.floor(xmin / px) * px
    gy1 = math.ceil(ymax / px) * px
    nx = int(math.ceil((xmax - gx0) / px))
    ny = int(math.ceil((gy1 - ymin) / px))
    # every strided lattice column / row centre -> its cell; counts are separable (north-up lattice)
    lc = np.arange(0, W, stride) + 0.5
    lr = np.arange(0, H, stride) + 0.5
    cx = np.floor((T.c + lc * T.a - gx0) / px).astype(int)
    cy = np.floor((gy1 - (T.f + lr * T.e)) / px).astype(int)
    nxc = np.bincount(cx[(cx >= 0) & (cx < nx)], minlength=nx)
    nyc = np.bincount(cy[(cy >= 0) & (cy < ny)], minlength=ny)
    den = np.outer(nyc, nxc).astype("float32")
    ci = np.floor((x - gx0) / px).astype(np.int64)
    ri = np.floor((gy1 - y) / px).astype(np.int64)
    return ri * nx + ci, (ny, nx), (gx0, gy1), den


def classify(cell, d, wet, n_cells, den, fad=None):
    """Class 1..5 per cell (0 = not shown), the tiles' rule: share of wet samples >= FRAC_MIN, class of the mean
    depth of the SEA samples; class 6 (FADED) where the faded samples outnumber the sea ones."""
    fad = np.zeros_like(wet) if fad is None else (fad & wet)
    sea = wet & ~fad
    wc = np.bincount(cell[sea], minlength=n_cells).astype("float32")
    fc = np.bincount(cell[fad], minlength=n_cells).astype("float32")
    ds = np.bincount(cell[sea], weights=d[sea], minlength=n_cells).astype("float32")
    dn = np.maximum(den.ravel(), 1)
    show = (wc + fc) / dn >= SITE.FRAC_MIN
    cls = np.zeros(n_cells, "uint8")
    with np.errstate(invalid="ignore", divide="ignore"):
        dep = ds / wc
    s_ = show & (wc >= fc)
    cls[s_] = (np.digitize(dep[s_], SITE.BINS_M) + 1).astype("uint8")
    cls[show & (fc > wc)] = len(SITE.DEPTH_COLOURS) + 1
    return cls


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument(
        "--px", type=float, default=60.0, help="UTM cell size (m) of the aggregation"
    )
    ap.add_argument(
        "--stride", type=int, default=2, help="lattice sampling stride (2 = 6.25 m)"
    )
    a = ap.parse_args()
    assert len(SITE.DEPTH_COLOURS) == len(SITE.BINS_M) + 1
    from nj_sfincs.validate import DEPTH_MIN as DM

    assert abs(DM - SITE.DEPTH_MIN) < 1e-9

    log("candidates (depth_cm > 0, stride", a.stride, ")")
    x, y, g, hpk, T, shape, rd = candidates(a.stride)
    log(f"{x.size:,} candidate samples")

    import netCDF4
    import xugrid as xu

    mp = rd / "sfincs_map.nc"
    log("mesh + point location", mp)
    ds = xu.open_dataset(str(mp))
    grid = ds.ugrid.grid
    idx = grid.locate_points(np.column_stack([x, y]))
    off = idx < 0
    log(f"located; {int(off.sum()):,} off the mesh")
    ds.close()
    with netCDF4.Dataset(str(mp)) as nc:
        nc.set_auto_mask(False)
        t = np.asarray(nc["time"][:], "float64")
        units = nc["time"].units
        log("time units:", units, "n", t.size)
        zs = np.asarray(
            nc["zs"][:], "float32"
        )  # whole variable, contiguous (CLAUDE.md: never fancy-index nc)
        zsmax = np.asarray(nc["zsmax"][:], "float32").max(axis=0)
    assert "2012-10-28 00:00:00" in units, units
    assert zs.shape == (t.size, grid.n_face), zs.shape
    times = TREF + (t * 1e3).astype("timedelta64[ms]")
    # depth()'s ground prefilter (stats.json ground_prefilter_m): a warped-bed NODATA (-99999) or ground below it
    # never counts; the strided warp windows can differ from depth()'s at their edges, so re-apply it here
    gmin = json.loads((SITE.WORK / SID / "stats.json").read_text())[
        "ground_prefilter_m"
    ]
    badg = ~np.isfinite(g) | (g < gmin)
    log(f"ground prefilter (>= {gmin} m): {int(badg.sum()):,} samples dropped")
    off |= badg
    fi = np.where(off, 0, idx)
    # consistency: zsmax - ground must reproduce depth_cm (cm rounding, float32)
    hchk = zsmax[fi] - g
    ok = ~off & np.isfinite(hchk)
    err = np.abs(hchk[ok] - hpk[ok])
    log(
        f"peak check (zsmax[face] - ground vs depth_cm): median {np.median(err) * 100:.2f} cm, "
        f"p99 {np.percentile(err, 99) * 100:.2f} cm, max {err.max() * 100:.1f} cm, "
        f"> 0.10 m: {int((err > 0.10).sum()):,}"
    )
    hpk = np.where(off, np.float32(0), hpk)  # the peak reference uses the same samples

    cell, (ny, nx), (gx0, gy1), den = cell_grid(T, shape, a.stride, a.px, x, y)
    n_cells = ny * nx
    log(f"UTM grid {nx} x {ny} at {a.px} m")

    # target: one EPSG:3857 grid covering the UTM grid, pixel ~= px on the ground at the mid latitude
    from pyproj import Transformer
    from rasterio.transform import from_origin
    from rasterio.warp import Resampling, reproject, transform_bounds

    utm_b = (gx0, gy1 - ny * a.px, gx0 + nx * a.px, gy1)
    west, south, east, north = transform_bounds("EPSG:32618", "EPSG:4326", *utm_b)
    to_m = Transformer.from_crs(4326, 3857, always_xy=True)
    mx0, my0 = to_m.transform(west, south)
    mx1, my1 = to_m.transform(east, north)
    mpx = a.px / math.cos(math.radians((south + north) / 2))
    mw, mh = int(math.ceil((mx1 - mx0) / mpx)), int(math.ceil((my1 - my0) / mpx))
    mx1, my1 = mx0 + mw * mpx, my0 + mh * mpx
    to_ll = Transformer.from_crs(3857, 4326, always_xy=True)
    lon0, lat0 = to_ll.transform(mx0, my0)
    lon1, lat1 = to_ll.transform(mx1, my1)
    utm_t = from_origin(gx0, gy1, a.px, a.px)
    merc_t = from_origin(mx0, my1, mpx, mpx)
    log(f"3857 image {mw} x {mh} px ({mpx:.1f} m mercator)")

    from PIL import Image

    pal = [0, 0, 0]
    for hx in SITE.DEPTH_COLOURS + SITE.FADED_COLOURS[:1]:
        pal += [int(hx[i : i + 2], 16) for i in (1, 3, 5)]

    def warp(cls):
        out = np.zeros((mh, mw), "uint8")
        reproject(
            source=cls.reshape(ny, nx),
            destination=out,
            src_transform=utm_t,
            src_crs="EPSG:32618",
            dst_transform=merc_t,
            dst_crs="EPSG:3857",
            src_nodata=0,
            dst_nodata=0,
            resampling=Resampling.nearest,
        )
        return out

    OUT.mkdir(parents=True, exist_ok=True)
    for old in OUT.glob("frame_*.png"):
        old.unlink()
    files, any_wet, nbytes, wet_cells, faded_cells = (
        [],
        np.zeros(n_cells, bool),
        0,
        [],
        [],
    )
    keep = {}
    for k in range(t.size):
        lev = zs[k][fi]
        d = lev - g
        wet = ~off & np.isfinite(d) & (d >= SITE.DEPTH_MIN)
        cls = classify(cell, d, wet, n_cells, den, lev > SITE.SEA_REACH_M)
        any_wet |= cls > 0
        wet_cells.append(int((cls > 0).sum()))
        faded_cells.append(int((cls == len(SITE.DEPTH_COLOURS) + 1).sum()))
        img = warp(cls)
        im = Image.fromarray(img, "P")
        im.putpalette(pal)
        fn = OUT / f"frame_{k:03d}.png"
        tmp = OUT / f".frame_{k:03d}.{os.getpid()}.png"
        im.save(tmp, optimize=True, transparency=0, bits=4)  # 7 colours + transparent
        os.replace(tmp, fn)
        nbytes += fn.stat().st_size
        files.append(fn.name)
        lab = str((times[k] + EDT).astype("datetime64[m]"))
        if lab in SHEETS_EDT:
            keep[lab] = img
        if k % 12 == 0:
            log(
                f"  frame {k}: {wet_cells[-1]:,} cells, {fn.stat().st_size / 1e3:.0f} kB"
            )
    # peak reference at the same resolution: the depth_cm samples themselves
    peak = classify(
        cell, hpk, hpk >= SITE.DEPTH_MIN, n_cells, den, (hpk + g) > SITE.SEA_REACH_M
    )
    n_peak, n_any = int((peak > 0).sum()), int(any_wet.sum())
    ratio = n_any / n_peak
    log(
        f"sanity: cells wet in any frame {n_any:,} / at the peak {n_peak:,} = {ratio:.3f}"
    )
    k_max = int(np.argmax(wet_cells))

    def edt_label(tt):
        dt = (tt + EDT).astype("datetime64[m]").astype(object)
        h = dt.hour % 12 or 12
        return f"{dt.day} Oct, {h} {'am' if dt.hour < 12 else 'pm'} EDT"

    man = {
        "what": "Hurricane Sandy, model flood depth on normally-dry land, hourly (2012 bed)",
        "rule": f"depth = water above the pixel ground >= {SITE.DEPTH_MIN} m on normally-dry land; a {a.px:.0f} m "
        f"cell is coloured when >= {SITE.FRAC_MIN:.0%} of its samples are wet; class = mean wet depth, edges "
        f"{list(SITE.BINS_M)} m",
        "bounds": [[round(lat0, 6), round(lon0, 6)], [round(lat1, 6), round(lon1, 6)]],
        "crs": "EPSG:3857-aligned image (linear in Web Mercator), for L.imageOverlay(url, bounds)",
        "size_px": [mw, mh],
        "pixel_m": a.px,
        "frames": files,
        "times_utc": [str(tt.astype("datetime64[m]")) + "Z" for tt in times],
        "labels_edt": [edt_label(tt) for tt in times],
        "colours": SITE.DEPTH_COLOURS,
        "faded_colour": SITE.FADED_COLOURS[0],
        "sea_reach_m": SITE.SEA_REACH_M,
        "faded_cells": faded_cells,
        "wet_cells": wet_cells,
        "frame_most_wet": k_max,
        "sanity_any_over_peak": round(ratio, 4),
        "total_bytes": nbytes,
        "built": time.strftime("%Y-%m-%d %H:%M"),
    }
    (OUT / "manifest.json").write_text(json.dumps(man, indent=1) + "\n")
    log(
        f"{len(files)} frames, {nbytes / 1e6:.1f} MB; most wet: frame {k_max} ({man['labels_edt'][k_max]})"
    )

    # contact sheets
    import geopandas as gpd
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.colors import ListedColormap

    CHECK.mkdir(parents=True, exist_ok=True)
    st = gpd.read_file(f"zip://{SITE.CENSUS}").to_crs(3857)
    cmap = ListedColormap(["#212946"] + SITE.DEPTH_COLOURS + SITE.FADED_COLOURS[:1])
    for lab, img in keep.items():
        fig, ax = plt.subplots(figsize=(7, 7 * mh / mw), dpi=150)
        ax.imshow(
            img,
            cmap=cmap,
            vmin=-0.5,
            vmax=6.5,
            extent=(mx0, mx1, my0, my1),
            interpolation="nearest",
        )
        st.boundary.plot(ax=ax, color="0.6", lw=0.5)
        ax.set_xlim(mx0, mx1)
        ax.set_ylim(my0, my1)
        ax.set_axis_off()
        ax.set_title(f"Sandy, 2012 bed: {lab} EDT", fontsize=10)
        fig.savefig(CHECK / f"frame_{lab.replace(':', '')}.png", bbox_inches="tight")
        plt.close(fig)
    log("contact sheets ->", CHECK)


if __name__ == "__main__":
    main()
