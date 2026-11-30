"""Deck overlays for the modern bed round b (2026-11-06). Both lower-only (:min), EPSG:32618, nodata -9999.

    python -I logs/modern_bed_b_2026-11-06/build_deck_overlays.py

1. deck_fix_v4b_modern = deck_fix_v4b (v1.1c's corrected deck carves) with ONE site patched, S08
   (user picker 11-06): the NJ 21 motorway_link ramp off Main St on the Passaic west bank
   (-74.13989, 40.79749; OSM way 28931320, bridge=yes layer 1, no waterway under it). v4b carves it to
   -3.3 / -3.8 m (a "4 m hole" under a ramp over ground). Patch: every v4b pixel within 60 m of the site
   is raised to the GROUND under the ramp = the 25th percentile of modern_land_2026 6-36 m outside the
   carved pixels (the deck pass's viaduct rule, logs/modern_decks_2026-11-04/m4_overlay.py), never above
   the v4b value's own modern-lidar deck (the build takes min(bed, overlay), so a value above the bed is
   a no-op). The 2012 bed (v1.1c) keeps v4b unchanged: that is a 1.2 / 2.0 note.
   -> elevation_modern_2026/b/deck_fix_v4b_modern/ (VRT over the ORIGINAL v4b tiles + the patched copy)
2. deck_fix_modern_b = the 11-04 modern deck pass's draft (auto REMOVE / LOWER-SILL ways, computed on
   the 1.0.0-recipe modern bed with deck_fix_v4) + the round-2 user sites whose final is a CARVE
   (user_decisions_2026-11-05.csv: M388, M364, M144 deck carve; M537, M271 carve to the channel — the
   withuser paint is a PARTIAL carve there, M271 to ~-1.08 m), taken from the withuser preview within
   80 m of each site. Short-list sites decided "min rule" (handled by split_modern_land.py rule 2 / B),
   "keep" (E3, M049, M064) or nbi_open (E4) are NOT painted.
   -> elevation_modern_2026/b/deck_fix_modern_b/
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
from pathlib import Path

os.environ.setdefault("PROJ_DATA", "/home/tpj8/nj_sandy_sfincs/micromamba/envs/sfincs/share/proj")
import pyproj  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import rasterio  # noqa: E402
from scipy.ndimage import distance_transform_edt  # noqa: E402

REPO = Path("/cache/home/tpj8/nj_bight_sfincs")
HERE = REPO / "logs/modern_bed_b_2026-11-06"
B = Path("/scratch/tpj8/nj_bight_sfincs_data/elevation_modern_2026/b")
V4B = REPO / "data/elevation_v4/deck_fix"
MLAND = REPO / "data/elevation_modern_2026/modern_land_2026.tif"
SCRM = Path("/scratch/tpj8/nj_bight_sfincs_data/modern_2026")
DECKS = REPO / "logs/modern_decks_2026-11-04"
ND = -9999.0
TO_UTM = pyproj.Transformer.from_crs(4326, 32618, always_xy=True)
S08 = (-74.139889, 40.797486)
CARVE_SITES = ["M388", "M364", "M144", "M537", "M271"]


def vrt(dst_dir: Path, name: str, files: list[str]):
    lst = dst_dir / "tiles.txt"
    lst.write_text("\n".join(files) + "\n")
    subprocess.run(["gdalbuildvrt", "-overwrite", "-srcnodata", str(ND), "-vrtnodata", str(ND),
                    "-input_file_list", str(lst), str(dst_dir / name)], check=True)


def tile_bounds(p):
    with rasterio.open(p) as r:
        return r.bounds


def v4b_modern(rep):
    d = B / "deck_fix_v4b_modern"
    if d.exists():
        shutil.rmtree(d)
    d.mkdir(parents=True)
    x0, y0 = TO_UTM.transform(*S08)
    tiles = sorted(V4B.glob("deck4b_*.tif"))
    out, patched = [], []
    for t in tiles:
        b = tile_bounds(t)
        if not (b.left - 60 <= x0 <= b.right + 60 and b.bottom - 60 <= y0 <= b.top + 60):
            out.append(str(t))
            continue
        with rasterio.open(t) as r:
            a = r.read(1)
            tr, prof = r.transform, r.profile.copy()
        rows, cols = np.indices(a.shape)
        xs, ys = rasterio.transform.xy(tr, rows.ravel(), cols.ravel())
        dist = np.hypot(np.array(xs) - x0, np.array(ys) - y0).reshape(a.shape)
        site = (a != ND) & (dist <= 60)
        if not site.any():
            out.append(str(t))
            continue
        # ground ring 6-36 m outside the carved pixels, on modern_land (sampled at the tile's pixel centres,
        # extended by a 36 m margin)
        res = tr.a
        pad = int(np.ceil(36 / res)) + 1
        H, W = a.shape
        big = np.zeros((H + 2 * pad, W + 2 * pad), bool)
        big[pad:pad + H, pad:pad + W] = site
        dd = distance_transform_edt(~big) * res
        ring = (dd >= 6) & (dd <= 36)
        rr, cc = np.where(ring)
        rx = tr.c + (cc - pad + 0.5) * res
        ry = tr.f - (rr - pad + 0.5) * res
        with rasterio.open(MLAND) as m:
            v = np.array([s[0] for s in m.sample(zip(rx, ry))], float)
        v = v[v != ND]
        ground = float(np.percentile(v, 25))
        new = a.copy()
        new[site] = np.maximum(a[site], ground)
        dst = d / t.name
        with rasterio.open(dst, "w", **prof) as w:
            w.write(new, 1)
        out.append(str(dst))
        patched.append(dict(tile=t.name, px=int(site.sum()), v4b_min=float(a[site].min()),
                            v4b_p50=float(np.median(a[site])), ground_p25=ground, ring_px=int(len(v))))
    vrt(d, "deck_fix_v4b_modern.vrt", out)
    rep["deck_fix_v4b_modern"] = dict(tiles=len(out), patched=patched)


def modern_b(rep):
    d = B / "deck_fix_modern_b"
    if d.exists():
        shutil.rmtree(d)
    d.mkdir(parents=True)
    draft = SCRM / "deck_fix_modern"
    wu = SCRM / "deck_fix_modern_withuser"
    C = pd.read_csv(DECKS / "out/modern/candidates.csv", low_memory=False)
    S = C[C.id.isin(CARVE_SITES)][["id", "lon", "lat"]]
    sx, sy = TO_UTM.transform(S.lon.values, S.lat.values)
    names = sorted({p.name for p in draft.glob("deck_*.tif")} | {p.name for p in wu.glob("deck_*.tif")})
    out, added = [], {s: 0 for s in CARVE_SITES}
    for n in names:
        srcs = {}
        for key, dd in (("draft", draft), ("user", wu)):
            if (dd / n).exists():
                with rasterio.open(dd / n) as r:
                    srcs[key] = (r.read(1), r.transform, r.profile.copy())
        # tiles are cropped to their data: paste both onto their union on the shared 1.5 m lattice
        res = next(iter(srcs.values()))[1].a
        X0 = min(t.c for _, t, _ in srcs.values())
        Y0 = max(t.f for _, t, _ in srcs.values())
        X1 = max(t.c + arr.shape[1] * res for arr, t, _ in srcs.values())
        Y1 = min(t.f - arr.shape[0] * res for arr, t, _ in srcs.values())
        Hh, Ww = int(round((Y0 - Y1) / res)), int(round((X1 - X0) / res))
        canvas = {}
        for key, (arr, t, _) in srcs.items():
            c = np.full((Hh, Ww), ND, "float32")
            r0, c0 = int(round((Y0 - t.f) / res)), int(round((t.c - X0) / res))
            c[r0:r0 + arr.shape[0], c0:c0 + arr.shape[1]] = arr
            canvas[key] = c
        tr = rasterio.Affine(res, 0, X0, 0, -res, Y0)
        prof = next(iter(srcs.values()))[2]
        prof.update(height=Hh, width=Ww, transform=tr)
        a = canvas.get("draft", np.full((Hh, Ww), ND, "float32"))
        if "user" in canvas:
            u = canvas["user"]
            extra = (u != ND) & (a == ND)
            if extra.any():
                rr, cc = np.where(extra)
                xs, ys = rasterio.transform.xy(tr, rr, cc)
                xs, ys = np.array(xs), np.array(ys)
                take = np.zeros(len(xs), bool)
                for sid, x, y in zip(S.id, sx, sy):
                    k = np.hypot(xs - x, ys - y) <= 80
                    added[sid] += int((k & ~take).sum())
                    take |= k
                a[rr[take], cc[take]] = u[rr[take], cc[take]]
        if not (a != ND).any():
            continue
        with rasterio.open(d / n, "w", **prof) as w:
            w.write(a, 1)
        out.append(str(d / n))
    vrt(d, "deck_fix_modern_b.vrt", out)
    rep["deck_fix_modern_b"] = dict(tiles=len(out), user_carve_px=added)


def main():
    rep = {}
    v4b_modern(rep)
    modern_b(rep)
    (HERE / "deck_overlays_summary.json").write_text(json.dumps(rep, indent=1))
    print(json.dumps(rep, indent=1))


if __name__ == "__main__":
    main()
