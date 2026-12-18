"""S3a (d): the ocean frontage (dune / seawall / bulkhead) on the face graph vs the pixel crest, per bed.

    python -I s4_frontage.py     (compute node, after s1_graph.py; ~15 min, < 30 G)

Line = the 11-22 beach-top line B (logs/seawall_crest_scan_2026-11-22/lines_R_B.npz, Sandy Hook -> Cape May, 5 m)
and its transects (status 'ok' only: inlets, jetties and fully built transects are skipped there).
Per transect, pixel crest = max of THIS bed's raster (final3 / final2) over beach top .. +120 m, building pixels
(both beds' cap10 footprints, +-4 m) excluded. Per 500 m stretch (100 transects):
  pixel sill  = p10 of its transect crests (the frontage's low points; lateral flow is free in pixels too)
  graph sill  = minimax level, on links inside the strip only, from strip faces 100-300 m seaward of B
                (z_zmin < 0) to strip faces 150-350 m landward of B; = the frontage the mesh sees
  beach level = median Sandy zsmax (2012 waves-off run) of wet strip faces 0-80 m seaward of B
Flag: pixel - graph > 0.30 m AND graph < beach level < pixel (Sandy crosses a frontage the bed would hold).
Fix = a weir along the transect crest points at the pixel crest (the Sea Bright form); consequence = raise the
links that polyline crosses to the crest, re-walk the whole graph, normally-dry area that switches at L.
Writes out/frontage_<bed>.csv.
"""

import sys

sys.path.insert(
    0, "/cache/home/tpj8/nj_bight_sfincs/logs/bed_sweep_2026-12-18/barriers"
)
import time

import numpy as np
import pandas as pd
from blib import OUT, RASTER, REPO, TO_LL, Graph, Mesh, Pixels, log
from scipy.sparse import coo_matrix  # noqa: F401
from scipy.spatial import cKDTree

SCAN = REPO / "logs/seawall_crest_scan_2026-11-22"
sys.path.insert(0, str(SCAN))
from coast_crest_scan import normals, smooth  # noqa: E402

BLDG = [
    REPO / "data/elevation_v4/bed_buildings_v4_cap10.tif",
    REPO / "data/elevation_modern_2026/nj2/bed_buildings_hybrid_cap10_nj2.tif",
]
t0 = time.time()
F = dict(np.load(OUT / "faces.npz", allow_pickle=False))
x, y, area = F["x"], F["y"], F["area"].astype("f8")
Lf = F["L_sandy"].astype("f8")
zs = F["zsmax"].astype("f8")
B = np.load(SCAN / "lines_R_B.npz")["B"]
nrm = normals(smooth(B, 41)) * -1
T = pd.read_csv(SCAN / "transects_bed2012.csv")
assert len(T) == len(B)
ok = (T.status == "ok").to_numpy()
bto = T.beachtop_off_m.to_numpy()
bl_px = [Pixels(p) for p in BLDG]
meshes = {b: Mesh(b) for b in ("2012", "2026")}
graph = Graph(meshes["2012"])
tree = cKDTree(np.c_[x, y])

# face offsets from B (signed, landward +) for faces within 600 m of B
Btree = cKDTree(B)
near = np.flatnonzero(meshes["2012"].active)
d, j = Btree.query(np.c_[x[near], y[near]], distance_upper_bound=600)
keep = np.isfinite(d)
near, j = near[keep], j[keep]
offs = (x[near] - B[j, 0]) * nrm[j, 0] + (y[near] - B[j, 1]) * nrm[j, 1]
face_j = np.full(x.size, -1, np.int64)
face_off = np.full(x.size, np.nan)
face_j[near], face_off[near] = j, offs

for b in ("2012", "2026"):
    m = meshes[b]
    cz = np.load(OUT / f"conn_{b}_storm.npz")
    w = m.sill(dict(zip(cz["weir_u"].tolist(), cz["weir_h"].tolist())))
    C = cz["C"].astype("f8")
    nd = np.load(OUT / f"bed_{b}.npz")["nd"]
    px = Pixels(RASTER[b])
    # pixel crest per ok transect
    crest = np.full(len(B), np.nan)
    cx = np.full(len(B), np.nan)
    cy = np.full(len(B), np.nan)
    zoff = np.arange(0, 121, 1.0)
    idx = np.flatnonzero(ok)
    for c0 in range(0, idx.size, 2000):
        ii = idx[c0 : c0 + 2000]
        o = bto[ii, None] + zoff[None, :]
        X = B[ii, 0, None] + nrm[ii, 0, None] * o
        Y = B[ii, 1, None] + nrm[ii, 1, None] * o
        P = px.sample(X, Y).reshape(X.shape)
        bl = np.zeros(X.shape, bool)
        for q in bl_px:
            bl |= np.isfinite(q.sample(X, Y).reshape(X.shape))
        b0 = bl.copy()
        for sh in (1, 2, 3, 4):
            bl |= np.roll(b0, sh, 1) | np.roll(b0, -sh, 1)
        P[bl] = np.nan
        good = np.isfinite(P).sum(1) >= 20
        k = np.nanargmax(np.where(np.isfinite(P), P, -99), axis=1)
        crest[ii[good]] = P[np.arange(len(ii)), k][good]
        cx[ii[good]] = X[np.arange(len(ii)), k][good]
        cy[ii[good]] = Y[np.arange(len(ii)), k][good]
    log(
        f"bed {b}: pixel crests on {np.isfinite(crest).sum():,} transects ({time.time() - t0:.0f}s)"
    )
    rows = []
    for s0 in range(0, len(B), 100):
        sl = np.arange(s0, min(s0 + 100, len(B)))
        cr = crest[sl]
        if np.isfinite(cr).sum() < 40:
            continue
        pix = float(np.nanpercentile(cr, 10))
        fs = np.flatnonzero((face_j >= s0) & (face_j < sl[-1] + 1))
        if fs.size < 10:
            continue
        o = face_off[fs]
        sea = fs[(o < -100) & (o > -300) & (m.z_zmin[fs] < 0)]
        beh = fs[(o > 150) & (o < 350)]
        beach = fs[(o > -80) & (o < 0)]
        bwet = beach[np.isfinite(zs[beach]) & (zs[beach] - m.z_zmin[beach] >= 0.10)]
        blev = float(np.median(zs[bwet])) if bwet.size else np.nan
        if sea.size == 0 or beh.size == 0:
            continue
        # strip minimax (links with both faces in the strip)
        inS = np.zeros(x.size, bool)
        inS[fs] = True
        e = np.flatnonzero(inS[m.nm] & inS[m.nmu] & m.act_uv)
        lv = {int(f): -99.0 for f in sea}
        import heapq

        adj = {}
        for ee in e:
            a_, c_ = int(m.nm[ee]), int(m.nmu[ee])
            adj.setdefault(a_, []).append((c_, w[ee]))
            adj.setdefault(c_, []).append((a_, w[ee]))
        hp = [(-99.0, f) for f in lv]
        heapq.heapify(hp)
        done = set()
        while hp:
            L0, f = heapq.heappop(hp)
            if f in done:
                continue
            done.add(f)
            for g, ww in adj.get(f, ()):
                v = ww if ww > L0 else L0
                if v < lv.get(g, np.inf):
                    lv[g] = v
                    heapq.heappush(hp, (v, g))
        gs = min(lv.get(int(f), np.inf) for f in beh)
        lon, lat = TO_LL.transform(
            B[sl[50 if sl.size > 50 else 0], 0], B[sl[50 if sl.size > 50 else 0], 1]
        )
        flag = (pix - gs > 0.30) and np.isfinite(blev) and (gs < blev < pix)
        rec = dict(
            bed=b,
            s0=int(s0),
            s_km=s0 * 0.005,
            lon=lon,
            lat=lat,
            n_ok=int(np.isfinite(cr).sum()),
            pixel_p10=pix,
            pixel_min=float(np.nanmin(cr)),
            pixel_p50=float(np.nanmedian(cr)),
            graph_sill=gs,
            beach_level=blev,
            flag=bool(flag),
            fix_move_km2=np.nan,
            fix_switch_km2=np.nan,
        )
        if flag:
            okc = np.isfinite(cx[sl])
            xp, yp, zp = cx[sl][okc], cy[sl][okc], crest[sl][okc]
            us = m.find_uv(
                xp.astype("f4"),
                yp.astype("f4"),
            )
            w2 = w.copy()
            for u, irow in us.items():
                h, _, _ = m.crest_at(
                    u, xp.astype("f4"), yp.astype("f4"), zp.astype("f4"), irow
                )
                w2[u] = max(w2[u], h)
            C2, _ = graph.connect(w2)
            dC = C2 - C
            mv = nd & np.isfinite(dC) & (np.abs(dC) > 0.10)
            sw = nd & np.isfinite(C2) & (C <= Lf) & (C2 > Lf)
            rec.update(
                fix_move_km2=area[mv].sum() / 1e6,
                fix_switch_km2=area[sw].sum() / 1e6,
                n_uv=len(us),
            )
        rows.append(rec)
    D = pd.DataFrame(rows)
    D.to_csv(OUT / f"frontage_{b}.csv", index=False, float_format="%.3f")
    log(
        f"bed {b}: {len(D)} stretches, {int(D.flag.sum())} flagged ({time.time() - t0:.0f}s)"
    )
