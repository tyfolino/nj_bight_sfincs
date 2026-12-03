"""Data for the AGU poster's model map (Model 2.0.1, the nj2 mesh). Writes ``model_*.{npz,csv}`` beside this script.

    python reports/agu_2026-12/maps/prep_model.py        (read-only on the run dir; ~1 min, ~2 G)

Reads the 2.0.1 premier (2012 bed) run dir: ``sfincs.nc`` (face centres, ``level``, ``mask``),
``sfincs_netsrcdisfile.nc`` (river inflows), ``sfincs.obs`` (gauge points), ``sfincs.weir`` (levee / dam / dike lines),
and its row in ``experiments/nj2w_bed2012/metrics.csv`` (which gauges carry an observed crest). The active faces are
binned onto a north-up UTM 18N grid holding the FINEST cell size present in each bin (a picture of the mesh): 100 m
for the whole domain, 25 m for the New York Harbor zoom.
"""

from pathlib import Path

import netCDF4
import numpy as np
import pandas as pd
from pyproj import Transformer

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
DOM = "nj2w_bed2012"
ARM = "p4-premier+struct-cohansey-checkvalve+weir-dikes-levees+weir-seabright"
RUN = ROOT / "experiments" / DOM / ARM
#: New York Harbor zoom (lon0, lon1, lat0, lat1)
ZOOM_LL = (-74.215, -73.895, 40.555, 40.885)


def bin_min(x, y, res, ext, b):
    """Finest cell size per b-m bin. A face larger than a bin paints every bin its square covers (the mesh's
    0.8 deg rotation is ignored: a picture), so coarse cells do not show as scattered centre dots."""
    nx = int(np.ceil((ext[1] - ext[0]) / b))
    ny = int(np.ceil((ext[3] - ext[2]) / b))
    g = np.full((ny, nx), np.inf, "f4")
    for r in np.unique(res):
        sel = res == r
        k = max(int(round(r / b)), 1)
        offs = (np.arange(k) - (k - 1) / 2.0) * b if k > 1 else np.zeros(1)
        for ox in offs:
            for oy in offs:
                ix = ((x[sel] + ox - ext[0]) // b).astype(int)
                iy = ((y[sel] + oy - ext[2]) // b).astype(int)
                ok = (ix >= 0) & (ix < nx) & (iy >= 0) & (iy < ny)
                np.minimum.at(g, (iy[ok], ix[ok]), np.float32(r))
    g[~np.isfinite(g)] = np.nan
    return g  # row 0 = south


def main():
    with netCDF4.Dataset(RUN / "sfincs.nc") as d:
        x = np.asarray(d["mesh2d_face_x"][:], "f8")
        y = np.asarray(d["mesh2d_face_y"][:], "f8")
        lev = np.asarray(d["level"][:]).astype(int)
        msk = np.asarray(np.ma.filled(d["mask"][:], 0)).astype(int)
        dx = float(d.dx)
    act = msk > 0
    res = dx / 2.0 ** (lev - 1)
    print(
        "faces",
        x.size,
        "active",
        int(act.sum()),
        "mask counts",
        np.bincount(msk).tolist(),
    )
    lv = {}
    for L in np.unique(lev):
        lv[int(res[lev == L][0])] = int((act & (lev == L)).sum())
    print("active by cell size (m):", lv)
    xa, ya, ra = x[act], y[act], res[act]
    ext = (
        np.floor(xa.min() / 1e3) * 1e3 - 2e3,
        np.ceil(xa.max() / 1e3) * 1e3 + 2e3,
        np.floor(ya.min() / 1e3) * 1e3 - 2e3,
        np.ceil(ya.max() / 1e3) * 1e3 + 2e3,
    )
    g100 = bin_min(xa, ya, ra, ext, 100.0)
    to_utm = Transformer.from_crs(4326, 32618, always_xy=True)
    zx, zy = to_utm.transform(
        [ZOOM_LL[0], ZOOM_LL[1], ZOOM_LL[1], ZOOM_LL[0]],
        [ZOOM_LL[2], ZOOM_LL[2], ZOOM_LL[3], ZOOM_LL[3]],
    )
    zext = (
        float(np.floor(min(zx))),
        float(np.ceil(max(zx))),
        float(np.floor(min(zy))),
        float(np.ceil(max(zy))),
    )
    g25 = bin_min(xa, ya, ra, zext, 25.0)
    forced = msk == 2
    # Model 1.1.0's forced faces in the zoom that 2.0 no longer forces: the old Narrows / Kill van Kull arms
    old = np.load(ROOT / "reports/poster_2026-11-13/fig1_data.npz")
    ox, oy = to_utm.transform(old["forced_lon"], old["forced_lat"])
    ox, oy = np.asarray(ox), np.asarray(oy)
    inz = (ox > zext[0]) & (ox < zext[1]) & (oy > zext[2]) & (oy < zext[3])
    from scipy.spatial import cKDTree

    dnew = cKDTree(np.c_[x[forced], y[forced]]).query(np.c_[ox, oy])[0]
    keep = inz & (dnew > 1000.0)
    print(
        "1.1.0 forced faces in the zoom no longer forced:",
        int(keep.sum()),
        "of",
        int(inz.sum()),
    )
    np.savez_compressed(
        HERE / "model_mesh.npz",
        g100=g100,
        ext=np.array(ext),
        g25=g25,
        zext=np.array(zext),
        forced_x=x[forced].astype("f4"),
        forced_y=y[forced].astype("f4"),
        old_forced_x=ox[keep].astype("f4"),
        old_forced_y=oy[keep].astype("f4"),
        n_faces=x.size,
        n_active=int(act.sum()),
        n_forced=int(forced.sum()),
        n_outflow=int((msk == 3).sum()),
        lev_res=np.array(sorted(lv)),
        lev_n=np.array([lv[k] for k in sorted(lv)]),
    )
    # inflows
    with netCDF4.Dataset(RUN / "sfincs_netsrcdisfile.nc") as s:
        sx, sy = np.asarray(s["x"][:]), np.asarray(s["y"][:])
        q = np.asarray(s["discharge"][:]).max(axis=0)
    pd.DataFrame(dict(x=sx, y=sy, qmax=q)).to_csv(
        HERE / "model_inflows.csv", index=False
    )
    # gauges: obs points; "scored" = an observed / published / pre-failure crest in the premier's metric row
    m = pd.read_csv(ROOT / "experiments" / DOM / "metrics.csv")
    row = m[m.iloc[:, 0] == ARM].iloc[-1]
    obs = []
    for line in (RUN / "sfincs.obs").read_text().splitlines():
        p = line.split()
        if len(p) >= 3:
            name = " ".join(p[2:]).strip('"')
            has = any(
                pd.notna(row.get(f"{k}_{name}_m"))
                for k in ("peak_err", "peak_err_pub", "peak_err_prefail")
            )
            obs.append((name, float(p[0]), float(p[1]), has))
    g = pd.DataFrame(obs, columns=["name", "x", "y", "has_obs"])
    g.to_csv(HERE / "model_gauges.csv", index=False)
    # weir lines (tekal blocks: name / nrows ncols / rows of x y z [cd])
    lines = (RUN / "sfincs.weir").read_text().splitlines()
    rows, i, k = [], 0, 0
    while i < len(lines):
        if not lines[i].strip():
            i += 1
            continue
        name = lines[i].strip()
        nr = int(lines[i + 1].split()[0])
        for j in range(nr):
            p = lines[i + 2 + j].split()
            rows.append((k, name, float(p[0]), float(p[1])))
        i += 2 + nr
        k += 1
    pd.DataFrame(rows, columns=["line", "name", "x", "y"]).to_csv(
        HERE / "model_weirs.csv", index=False
    )
    print(
        f"inflows {len(sx)}  gauges {len(g)} (with an observed crest {int(g.has_obs.sum())})  weir lines {k}"
    )
    print("forced faces", int(forced.sum()), "outflow faces", int((msk == 3).sum()))
    print("ext", ext, "zoom", zext)


if __name__ == "__main__":
    main()
