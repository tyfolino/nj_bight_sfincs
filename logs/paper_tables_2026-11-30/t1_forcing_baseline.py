"""Table 1: forcing-product baseline vs SFINCS at the scored Sandy HWMs (A2 F2, A4 #5). Read-only.

usage: python t1_forcing_baseline.py <run_dir> [--naccs <npz>] [--offsets <csv>]

SFINCS: the scorer's level (median of wet pixels, 50 m = +-16 px square on the native 3.125 m
floodmap, ground cap 0.5 m, dry marks at window ground; q <= 2 in-ring marks; self-checked against
metrics.csv). Two baselines, each the peak over the RUN window (sfincs.inp tstart..tstop), minus
the observed mark:

  SP  NACCS at the nearest ALWAYS-VALID save point: every point of the parsed NACCS Sandy archive
      (data/nj2_design/naccs/_sandy_parsed_nj2.npz, 2,493 points) with no dry flag in the run
      window, LMSL -> NAVD88 sampled per point from NOAA's offline VDatum TSS grids (the boundary
      builder's primary source), else the builder's cached table, else the nearest cached point.
      = "what the forcing PRODUCT says at the mark".
  BP  the nearest FORCED boundary point of the staged run (sfincs_netbndbzsbzifile.nc, already
      NAVD88). = "what a model that only carried its own boundary would say" (A4's definition).

Both are also computed with A2's original rule (nearest save point with ANY valid value, no
always-wet screen), to reconcile the audit's two numbers.

Distance from the forced line = distance from the mark to the nearest FORCED face centre
(sfincs.nc mask == 2), split < 3 km / 3-10 km / > 10 km. Skill = 1 - MSE_model / MSE_baseline.
"""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

import common as C  # noqa: E402

NPZ = C.ROOT / "data/nj2_design/naccs/_sandy_parsed_nj2.npz"
OFFS = C.ROOT / "data/nj2_design/naccs/vdatum_lmsl_navd88_nj2.csv"


def naccs_points(npz, offsets, t0, t1, epsg):
    import pyproj
    from scipy.spatial import cKDTree

    z = np.load(npz, allow_pickle=True)
    wl = z["wl"].astype(float)
    wl[wl < -9000] = np.nan
    t = pd.to_datetime(z["times"], format="%Y%m%d%H%M")
    w = (t >= t0) & (t <= t1)
    sub = wl[:, w]
    anyv = np.isfinite(sub).any(axis=1)
    allv = np.isfinite(sub).all(axis=1)
    pk = np.where(anyv, np.nanmax(np.where(np.isfinite(sub), sub, -np.inf), axis=1), np.nan)
    tf = pyproj.Transformer.from_crs(4326, epsg, always_xy=True)
    x, y = tf.transform(z["lon"], z["lat"])
    # LMSL -> NAVD88 per point: NOAA's offline VDatum TSS grids (the boundary builder's own
    # primary source, same grid order), then the builder's cached per-point table, then the
    # nearest cached point (its distance is kept as a column).
    xo, src = _grid_offsets(np.asarray(z["lon"], float), np.asarray(z["lat"], float))
    off = pd.read_csv(offsets)
    om = dict(zip(off.sp_id.astype(int), off.offset_navd88_m))
    tab = np.array([om.get(int(s), np.nan) for s in z["sp"]])
    use = ~np.isfinite(xo) & np.isfinite(tab)
    xo[use], src[use] = tab[use], "table"
    have = np.isfinite(tab)
    d0, i0 = cKDTree(np.c_[x[have], y[have]]).query(np.c_[x, y])
    nn = ~np.isfinite(xo)
    off_d = np.where(nn, d0, 0.0)
    xo[nn], src[nn] = tab[have][i0][nn], "nearest-table"
    return pd.DataFrame(dict(sp=z["sp"], x=x, y=y, peak=pk + xo, allv=allv, anyv=anyv,
                             offset=xo, offset_src=src, offset_from_m=off_d))


VDATUM_GRIDS = C.ROOT / "data/NACCS/vdatum_grids"
VDATUM_GRID_ORDER = ("NJncstemb11_8301", "NYNJhbr33_8301", "NJscstemb21_8301",
                     "NJcstemb12_8301", "DEdelbay22_8301", "NJVAmab22_8301")


def _grid_offsets(lon, lat):
    """Copy of scripts/build_naccs_boundary.py::_grid_offsets (2026-11-30): offset to ADD to an
    LMSL level = -tss, from the 2019 NAVD88-referenced VDatum grids; nan where none covers."""
    import rasterio

    off = np.full(len(lon), np.nan)
    src = np.array([""] * len(lon), dtype=object)
    for name in VDATUM_GRID_ORDER:
        f = VDATUM_GRIDS / f"{name}_tss.gtx"
        if not f.exists():
            continue
        with rasterio.open(f) as d:
            todo = np.flatnonzero(~np.isfinite(off))
            if not len(todo):
                break
            xx = lon[todo] % 360.0
            inb = ((d.bounds.left <= xx) & (xx <= d.bounds.right)
                   & (d.bounds.bottom <= lat[todo]) & (lat[todo] <= d.bounds.top))
            if not inb.any():
                continue
            k = todo[inb]
            v = np.array([s[0] for s in d.sample(zip(xx[inb], lat[k]))], dtype="float64")
            ok = v > -80.0
            off[k[ok]] = -v[ok]
            src[k[ok]] = f"grid {name}"
    return off, src


def boundary_points(rd, t0, t1):
    import xarray as xr

    b = xr.open_dataset(rd / "sfincs_netbndbzsbzifile.nc")
    zs = b["zs"].sel(time=slice(t0, t1))
    pk = zs.max("time").values
    return pd.DataFrame(dict(x=b["x"].values, y=b["y"].values, peak=pk))


def forced_faces(rd):
    import netCDF4 as nc

    ds = nc.Dataset(rd / "sfincs.nc")
    ds.set_auto_mask(False)
    m = ds["mask"][:] == 2
    return ds["mesh2d_face_x"][:][m], ds["mesh2d_face_y"][:][m]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("run_dir")
    ap.add_argument("--naccs", default=str(NPZ))
    ap.add_argument("--offsets", default=str(OFFS))
    ap.add_argument("--refresh", action="store_true")
    a = ap.parse_args()
    from scipy.spatial import cKDTree

    df = C.mark_table(a.run_dir, refresh=a.refresh)
    rd, dom, arm = C.activate(a.run_dir)
    from nj_sfincs import domain as D

    epsg = D.active().epsg
    _, t0, t1, _ = C.inp_times(rd)
    s = C.scored(df).reset_index(drop=True)
    s["res_model"] = s.res_median_r50_cap
    xy = np.c_[s.x, s.y]

    sp = naccs_points(a.naccs, a.offsets, t0, t1, epsg)
    for tag, sel in (("sp", sp.allv.values), ("sp_any", sp.anyv.values)):
        q = sp[sel].reset_index(drop=True)
        d, j = cKDTree(np.c_[q.x, q.y]).query(xy)
        s[f"res_{tag}"] = q.peak.values[j] - s.obs.values
        s[f"d_{tag}_km"] = d / 1e3
        s[f"id_{tag}"] = q.sp.values[j]
        s[f"offset_from_km_{tag}"] = q.offset_from_m.values[j] / 1e3
        s[f"offset_src_{tag}"] = q.offset_src.values[j]
        s[f"offset_{tag}"] = q.offset.values[j]
    bp = boundary_points(rd, t0, t1)
    d, j = cKDTree(np.c_[bp.x, bp.y]).query(xy)
    s["res_bp"] = bp.peak.values[j] - s.obs.values
    s["d_bp_km"] = d / 1e3
    fx, fy = forced_faces(rd)
    d, _ = cKDTree(np.c_[fx, fy]).query(xy)
    s["d_forced_km"] = d / 1e3
    s["dist_bin"] = pd.cut(s.d_forced_km, [-1, 3, 10, 1e9], labels=["<3 km", "3-10 km", ">10 km"])

    def row(tag, m):
        q = s[m]
        out = dict(group=tag, n=len(q))
        for k, lab in (("res_model", "sfincs"), ("res_sp", "naccs_sp"), ("res_bp", "bndpt"),
                       ("res_sp_any", "naccs_sp_anyvalid")):
            st = C.stats(q[k])
            out.update({f"{lab}_rmse": st["rmse"], f"{lab}_bias": st["bias"], f"{lab}_medae": st["medae"]})
        out["skill_vs_sp"] = 1 - out["sfincs_rmse"] ** 2 / out["naccs_sp_rmse"] ** 2
        out["skill_vs_bp"] = 1 - out["sfincs_rmse"] ** 2 / out["bndpt_rmse"] ** 2
        out["median_d_sp_km"] = q.d_sp_km.median()
        out["median_d_forced_km"] = q.d_forced_km.median()
        return out

    lake = s.lake_blocked.values
    rows = []
    for sub, base in (("all", np.ones(len(s), bool)), ("without_lake", ~lake)):
        rows.append(row(f"{sub}", base))
        for b in ("<3 km", "3-10 km", ">10 km"):
            rows.append(row(f"{sub} | forced line {b}", base & (s.dist_bin == b).values))
    for b, q in s.groupby("basin"):
        rows.append(row(f"basin {b}", (s.basin == b).values))
    t = pd.DataFrame(rows)
    od = C.out_dir(rd)
    t.to_csv(od / "t1_forcing_baseline.csv", index=False, float_format="%.4f")
    s.drop(columns=[c for c in s.columns if c.startswith(("res_median", "res_max", "res_nearest", "wet_", "ncap", "nwet", "ground_r"))]).to_csv(
        od / "t1_per_mark.csv", index=False, float_format="%.4f")

    with open(od / "t1_forcing_baseline.txt", "w") as f:
        f.write(f"Table 1 - {arm} ({dom}); window {t0} .. {t1}\n{C.selfcheck(rd, df)}\n")
        f.write(f"NACCS save points: {len(sp)} parsed, {int(sp.allv.sum())} always-valid in the window, "
                f"{int(sp.anyv.sum())} with any valid value; forced boundary points {len(bp)}; forced faces {fx.size}\n")
        f.write("RMSE / bias / med|e| (m); skill = 1 - MSE_sfincs / MSE_baseline\n\n")
        f.write(f"{'group':34s} {'n':>4s} | {'SFINCS':^20s} | {'NACCS save pt':^20s} | {'boundary pt':^20s} | skill SP  BP\n")
        for _, r in t.iterrows():
            f.write(f"{r.group:34s} {r.n:4d} | {r.sfincs_rmse:.3f} {r.sfincs_bias:+.3f} {r.sfincs_medae:.3f} | "
                    f"{r.naccs_sp_rmse:.3f} {r.naccs_sp_bias:+.3f} {r.naccs_sp_medae:.3f} | "
                    f"{r.bndpt_rmse:.3f} {r.bndpt_bias:+.3f} {r.bndpt_medae:.3f} | {r.skill_vs_sp:+.2f} {r.skill_vs_bp:+.2f}\n")
        f.write("\nreconciliation (all marks): NACCS any-valid nearest point (A2's rule) RMSE "
                f"{t.loc[0, 'naccs_sp_anyvalid_rmse']:.3f} bias {t.loc[0, 'naccs_sp_anyvalid_bias']:+.3f}; "
                f"marks whose nearest any-valid point is NOT always-valid: {int((s.id_sp != s.id_sp_any).sum())}\n")
        f.write(f"median distance mark -> nearest always-valid save point {s.d_sp_km.median():.2f} km, "
                f"-> nearest boundary point {s.d_bp_km.median():.2f} km, -> forced line {s.d_forced_km.median():.2f} km\n")
        f.write("datum source of the marks' always-valid save points: "
                + str(s.offset_src_sp.value_counts().to_dict()) + "\n")
        f.write("datum source of all parsed save points: " + str(sp.offset_src.value_counts().to_dict()) + "\n")
        f.write(f"corr(res_sfincs, res_naccs_sp) = {np.corrcoef(s.res_model, s.res_sp)[0, 1]:.3f}\n")
    print((od / "t1_forcing_baseline.txt").read_text())


if __name__ == "__main__":
    main()
