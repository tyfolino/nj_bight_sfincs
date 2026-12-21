"""Which Table S3 rule made the FINE side of each resolution jump, and how often each kind of jump is noisy.
J over hours 3-6 only (hours 0-3 are the river spin-up). Read-only.
usage: python attribute_rules.py <cut_dir> <out.txt>"""

import json
import sys

import numpy as np
import shapely
import xarray as xr
from shapely.geometry import shape

G, OUT = sys.argv[1], sys.argv[2]
q = xr.open_dataset(f"{G}/sfincs.nc")
s = xr.open_dataset(f"{G}/sfincs_subgrid.nc")
m = xr.open_dataset(f"{G}/sfincs_map.nc")
lev = q.level.values.astype(int)
fx, fy = q.mesh2d_face_x.values, q.mesh2d_face_y.values
zmin, zmax, vol = s.z_zmin.values, s.z_zmax.values, s.z_volmax.values
size = 200 / 2.0 ** (lev - 1)
mg = zmax - vol / size**2  # mean ground
zs = m.zs.values.astype(np.float32)[36:73:2]  # hours 3-6 at 600 s
wet = np.all(np.isfinite(zs), axis=0) & (np.nanmin(zs, axis=0) > zmin + 0.05)
J = np.full(lev.size, np.nan, np.float32)
J[wet] = np.std(np.diff(zs[:, wet], 2, axis=0), axis=0)
nb = q.mesh2d_face_faces.values
nb = np.where(np.isfinite(nb), nb, -1).astype(np.int64)
ok = nb >= 0
nbc = np.clip(nb, 0, None)
finer_nb = ok & (lev[nbc] > lev[:, None])
coarser_nb = ok & (lev[nbc] < lev[:, None])
# jump faces on the COARSE side (have a finer neighbour) and the FINE side (have a coarser neighbour)
fam_of = {
    "25 m on developed": "developed (25 m, bed -1..+5)",
    "NARROWER than 50 m": "narrow channel (25 m)",
    "50 m on every NHD": "NHD river area (50 m)",
    "12.5 m within 25 m": "gauged channel (12.5 m)",
    "within 6 km of the forced": "surf (25 m, 6 km)",
    "50 m below +3": "bed < +3 m (50 m)",
    "100 m below +10": "bed < +10 m (100 m)",
}
fe = json.load(open("data/nj3r_design/refinement_nj3r.geojson"))["features"]
fam = np.array(
    [
        next((v for k, v in fam_of.items() if k in f["properties"]["why"]), "other")
        for f in fe
    ]
)
rl = np.array([f["properties"]["refinement_level"] for f in fe])
geoms = [shape(f["geometry"]) for f in fe]
tree = shapely.STRtree(geoms)
fine = np.flatnonzero(
    coarser_nb.any(axis=1) & (q.mask.values > 0)
)  # fine side of every jump
pts = shapely.points(fx[fine], fy[fine])
pi, gi = tree.query(pts, predicate="within")
# the polygon whose level equals the face's level (refinement_level 1..4 -> mesh level 2..5)
best = {}
for p, g in zip(pi, gi):
    if rl[g] + 1 == lev[fine[p]]:
        best.setdefault(p, fam[g])
miss = np.array([p for p in range(fine.size) if p not in best])
if miss.size:  # a split parent's child can sit just outside the polygon: nearest polygon of that level within 1 parent cell
    pi2, gi2 = tree.query(
        shapely.points(fx[fine[miss]], fy[fine[miss]]),
        predicate="dwithin",
        distance=50.0,
    )
    d2 = shapely.distance(
        shapely.points(fx[fine[miss[pi2]]], fy[fine[miss[pi2]]]),
        np.array(geoms, dtype=object)[gi2],
    )
    order = np.argsort(d2)
    for k in order:
        p_, g_ = miss[pi2[k]], gi2[k]
        if rl[g_] + 1 == lev[fine[p_]] and p_ not in best:
            best[p_] = fam[g_]
ffam = np.array([best.get(p, "unattributed") for p in range(fine.size)])
# a fine-side face's jump is noisy if it or its coarser neighbour is noisy (hours 3-6)
Jn = np.where(np.isfinite(J), J, 0)
cn = np.where(coarser_nb[fine], Jn[nbc[fine]], 0).max(axis=1)
noisy = (Jn[fine] > 0.05) | (cn > 0.05)
wetj = wet[fine] | np.where(coarser_nb[fine], wet[nbc[fine]], False).any(axis=1)
keep = wetj
fine, noisy, cn, ffam = fine[keep], noisy[keep], cn[keep], ffam[keep]
contr = np.abs(
    mg[fine][:, None] - np.where(coarser_nb[fine], mg[nbc[fine]], mg[fine][:, None])
).max(axis=1)
lines = [
    f"WET fine-side jump faces (the face or its coarser nbr always wet): {fine.size:,}; noisy jump (the face or its coarser nbr J>0.05, hours 3-6): {noisy.sum():,}",
    f"{'rule that made the fine side':34s} {'faces':>9s} {'noisy':>7s} {'rate %':>7s} {'share %':>8s} {'rate, |d mean ground|>=3m':>26s}",
]
for f_ in sorted(set(ffam), key=lambda x: -np.sum(noisy & (ffam == x))):
    c = ffam == f_
    h = c & (contr >= 3)
    lines.append(
        f"{f_:34s} {c.sum():9,d} {np.sum(noisy & c):7,d} {100 * np.mean(noisy[c]):7.2f} {100 * np.sum(noisy & c) / noisy.sum():8.1f} "
        f"{100 * np.mean(noisy[h]) if h.any() else float('nan'):17.2f} (n={h.sum():,})"
    )
lines.append("\nall fine-side jump faces by |mean-ground step| to the coarser nbr:")
for a, b in [(0, 1), (1, 3), (3, 6), (6, 99)]:
    c = (contr >= a) & (contr < b)
    lines.append(
        f"   {a}-{b} m: {c.sum():9,d} faces, noisy {100 * np.mean(noisy[c]):6.2f} %"
    )
open(OUT, "w").write("\n".join(lines) + "\n")
print("\n".join(lines))
np.savez_compressed(
    OUT.replace(".txt", ".npz"),
    fine=fine,
    fam=ffam,
    noisy=noisy,
    contr=contr.astype(np.float32),
    J=J,
)
