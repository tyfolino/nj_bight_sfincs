"""Put run 3's inputs on a TEST mesh dir (sfincs.nc + sfincs_subgrid.nc in it), next to a finished 6 h cut of run 3.

    NJ_DOMAIN=nj3r python stage.py <mesh_dir> <cut_dir> [--smoke]   stage
    NJ_DOMAIN=nj3r python stage.py --verify <cut_dir> <tmp_dir>     recompute run 3's own per-face inputs, compare

Per FACE, rebuilt on the new mesh: face z (the subgrid mean ground, scripts/setup_face_z.py), scs (hydromt create_cn),
sfincs_cnb.nc (nj_sfincs/infiltration.py, run 3's `effective`). By COORDINATE, so linked as they are: weir, drains, obs,
cross-sections, boundary points, meteo. River sources: linked, or rewritten if one sits on an inactive face (moved to the
nearest active one, as model._snap_sources_to_active_faces). Run 3 has no initial-state file (zsini 0).
--smoke drops the river sources outside the box mesh (the engine crashes on one).
"""

import json
import os
import shutil
import sys
from pathlib import Path

import nj_sfincs  # noqa: F401

import netCDF4
import numpy as np
import xarray as xr
from hydromt_sfincs import SfincsModel
from scipy.spatial import cKDTree

from nj_sfincs import domain as D
from nj_sfincs import infiltration
from nj_sfincs.config import ROOT, BaseConfig

sys.path[:0] = [str(ROOT / "scripts"), str(Path(__file__).parent)]
from faces import Faces  # noqa: E402
from setup_face_z import VOLUME_FLOOR, mean_ground  # noqa: E402

PER_FACE = {"sfincs.nc", "sfincs_subgrid.nc", "sfincs_cnb.nc", "sfincs_cnb.json"}
OUTPUTS = {"sfincs_map.nc", "sfincs_his.nc", "sfincs.log", "sfincs_log.txt", "gate_run.txt", "gate_source.txt"}
SRC = "sfincs_netsrcdisfile.nc"


def face_z(d):
    z, mask, zmean, zmax = mean_ground(d / "sfincs.nc", d / "sfincs_subgrid.nc")
    return np.where((mask > 0) & np.isfinite(zmean) & (zmax > VOLUME_FLOOR), zmean, z)


def scs(d, tmp):
    """hydromt's create_cn on the mesh, in a scratch model dir that only links sfincs.nc (nothing is written)."""
    shutil.rmtree(tmp, ignore_errors=True)
    tmp.mkdir()
    os.symlink((d / "sfincs.nc").resolve(), tmp / "sfincs.nc")
    (tmp / "sfincs.inp").write_text("epsg                 = 32618\nqtrfile              = sfincs.nc\n")
    sf = SfincsModel(str(tmp), data_libs=BaseConfig().data_libs, mode="r")
    sf.quadtree_infiltration.create_cn(cn=D.active().cn_dataset, antecedent_moisture=None, nrmax=2000)
    v = np.asarray(sf.quadtree_grid.data["scs"].values)
    shutil.rmtree(tmp)
    return v


def same(name, a, b):
    a, b = np.asarray(a), np.asarray(b)
    n = int((~((a == b) | (np.isnan(a) & np.isnan(b)))).sum())
    print(f"  {name}: {n:,} of {a.size:,} faces differ" + (f", max {np.nanmax(np.abs(a - b)):.3g}" if n else ""))
    return n == 0


def verify(cut, tmp):
    ref = {k: netCDF4.Dataset(cut / "sfincs.nc")[k][:].filled(np.nan) for k in ("z", "scs")}
    s = scs(cut, tmp / "_cn_verify")
    ok = [same("face z", face_z(cut).astype(ref["z"].dtype), ref["z"]), same("scs", s.astype(ref["scs"].dtype), ref["scs"])]
    w = tmp / "_cnb_verify"
    w.mkdir(exist_ok=True)
    (w / "sfincs.nc").unlink(missing_ok=True)
    os.symlink((cut / "sfincs.nc").resolve(), w / "sfincs.nc")
    j = json.loads((cut / "sfincs_cnb.json").read_text())
    infiltration.write_cnb_inputs(w, j["effective"], j["ksat_source"], 32618, "sfincs.nc")
    with netCDF4.Dataset(w / "sfincs_cnb.nc") as a, netCDF4.Dataset(cut / "sfincs_cnb.nc") as b:
        ok += [same(f"cnb {k}", a[k][:].filled(np.nan), b[k][:].filled(np.nan)) for k in ("smax", "seff", "ks")]
    shutil.rmtree(w)
    print("VERIFY " + ("IDENTICAL: this script rebuilds run 3's own per-face inputs" if all(ok) else "🔴 DIFFERENT"))
    return 0 if all(ok) else 1


def sources(d, cut, f, smoke):
    act = f.mask > 0
    with xr.open_dataset(cut / SRC) as ds:
        ds = ds.load()
    x, y = ds.x.values.astype(float), ds.y.values.astype(float)
    i = f.at(x, y)
    bad = (i < 0) | ~act[np.maximum(i, 0)]
    fa = np.flatnonzero(act)
    if bad.any():
        dist, j = cKDTree(np.c_[f.x[fa], f.y[fa]]).query(np.c_[x, y])
        far = bad & (dist > 300)
        if far.any() and not smoke:
            raise SystemExit(f"🔴 {far.sum()} sources > 300 m from an active face: {np.flatnonzero(far)}")
        for k in np.flatnonzero(bad & ~far):
            print(f"  source {k} on an inactive face: moved {dist[k]:.0f} m")
            x[k], y[k] = f.x[fa[j[k]]], f.y[fa[j[k]]]
        ds["x"].values[:], ds["y"].values[:] = x, y
        dim = ds["x"].dims[0]
        ds = ds.isel({dim: np.flatnonzero(~far)})
        ds.to_netcdf(d / (SRC + ".tmp"))
        os.replace(d / (SRC + ".tmp"), d / SRC)
    else:
        link(cut / SRC, d / SRC)
    print(f"  sources: {len(x)}, {int(bad.sum())} were not on an active face, {ds.sizes[ds['x'].dims[0]]} staged")


def link(p, q):
    q.unlink(missing_ok=True)
    os.link(p, q)


def stage(d, cut, smoke):
    zn, s = face_z(d), scs(d, d / "_cn")
    tmp = d / "sfincs.nc.tmp"
    shutil.copyfile(d / "sfincs.nc", tmp)  # a fresh inode, swapped in whole
    with netCDF4.Dataset(tmp, "r+") as m:
        m["z"][:] = zn
        if "scs" not in m.variables:
            m.createVariable("scs", "f8", m["z"].dimensions, fill_value=np.nan)
        m["scs"][:] = s
    os.replace(tmp, d / "sfincs.nc")
    j = json.loads((cut / "sfincs_cnb.json").read_text())
    print("  cnb", infiltration.write_cnb_inputs(d, j["effective"], j["ksat_source"], 32618, "sfincs.nc"))
    f, act = Faces(d / "sfincs.nc"), None
    act = f.mask > 0
    for p in sorted(cut.iterdir()):
        if p.is_file() and p.name not in PER_FACE | OUTPUTS | {"sfincs.inp", SRC}:
            link(p, d / p.name)
    sources(d, cut, f, smoke)
    (d / "sfincs.inp").unlink(missing_ok=True)
    shutil.copyfile(cut / "sfincs.inp", d / "sfincs.inp")
    # points the engine drops silently or with one log line
    fc = Faces(cut / "sfincs.nc")
    for ln in open(d / "sfincs.obs"):
        x, y = (float(v) for v in ln.split()[:2])
        i, k = f.at([x], [y])[0], fc.at([x], [y])[0]
        if i < 0 or not act[i]:
            print(f"  ⚠️ gauge not on an active face: {ln.split(chr(34))[1]}") if not smoke else None
        elif f.lev[i] != fc.lev[k]:
            print(f"  gauge {ln.split(chr(34))[1]}: {fc.size[k]:.0f} m face -> {f.size[i]:.0f} m")
    for k, ln in enumerate(open(d / "sfincs.drn")):
        v = [float(t) for t in ln.split()[:4]]
        i = f.at(v[0::2], v[1::2])
        if (i < 0).any() or not act[np.maximum(i, 0)].all() or i[0] == i[1]:
            print(f"  ⚠️ drain {k}: an end is off the active mesh, or both ends on one face") if not smoke else None
    for ln in open(d / "sfincs.inp"):
        k, _, v = (t.strip() for t in ln.partition("="))
        if k.endswith("file") and v and not (d / v).exists():
            raise SystemExit(f"🔴 {k} = {v} is not in {d}")
    (d / "staged.done").write_text("ok\n")
    print(f"staged {d}: {act.sum():,} active faces")
    return 0


if __name__ == "__main__":
    args = [Path(p) for p in sys.argv[1:] if not p.startswith("--")]
    if "--verify" in sys.argv:
        sys.exit(verify(args[0], args[1]))
    sys.exit(stage(args[0], args[1], "--smoke" in sys.argv))
