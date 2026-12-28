"""A small Cape Henlopen model cut from the nj30 6 h tide run: same mesh and tables, everything > R m from the patch switched off,
the cut edge forced with the same boundary file. usage: local.py <name> [--unforce METRES] [--r R] [key=value ...]
--unforce D: forced cells of the REAL line within D m of the patch become closed (mask 1) instead of forced."""
import argparse, os, shutil, subprocess, sys
from pathlib import Path
import netCDF4, numpy as np
from pyproj import Transformer
H = Path("/cache/home/tpj8/nj_bight_sfincs"); sys.path.insert(0, str(H / "logs/mesh_buffer_2026-12-22"))
from faces import Faces
ap = argparse.ArgumentParser(); ap.add_argument("name"); ap.add_argument("--unforce", type=float, default=0); ap.add_argument("--above", type=float, default=99., help="with --unforce: only cells with ground above -ABOVE m"); ap.add_argument("--r", type=float, default=6000)
ap.add_argument("--mask", help="npy of (cell, flag) edits, from notch.py"); ap.add_argument("--src", default="/scratch/tpj8/rebuild_nj30_2026-12-22/t2012"); ap.add_argument("--threads", type=int, default=4); ap.add_argument("--hours", type=float, default=6); ap.add_argument("--bay", action="store_true"); ap.add_argument("--wind", action="store_true", help="keep wind and air pressure (fable copy)"); ap.add_argument("--bnd", help="another boundary file (fable copy)"); ap.add_argument("sets", nargs="*")
a = ap.parse_args(); assert a.name.startswith("fr_"); S = Path(a.src); D = Path("/scratch/tpj8/henlopen_2026-12-27") / a.name
shutil.rmtree(D, ignore_errors=True); D.mkdir(parents=True)
for f in ("sfincs_subgrid.nc",) + (("sfincs_netamuv.nc", "sfincs_netamp.nc") if a.wind else ()): os.link(S / f, D / f)
if a.bnd: shutil.copyfile(a.bnd, D / "sfincs_netbndbzsbzifile.nc")
else: os.link(S / "sfincs_netbndbzsbzifile.nc", D / "sfincs_netbndbzsbzifile.nc")
F = Faces(S / "sfincs.nc"); X, Y = Transformer.from_crs(4326, 32618, always_xy=True).transform(-75.0898, 38.8025)
r = np.hypot(F.x - X, F.y - Y); 
if a.mask: e = np.load(a.mask); F.mask = F.mask.copy(); F.mask[e[:, 0]] = e[:, 1]; print("mask edits", len(e))
mk = F.mask.copy(); mk[(r > a.r)] = 0
if a.bay:      # the whole lower Delaware Bay below lat 39.30, ground under +2 m, closed at the upriver cut: a real tidal current past the cape
    lon, lat = Transformer.from_crs(32618, 4326, always_xy=True).transform(F.x, F.y)
    zb = netCDF4.Dataset(S / "sfincs_subgrid.nc")["z_zmin"][:].filled(np.nan)
    assert len(zb) == len(mk); mk = np.where((lat < 39.30) & (lon < -74.80) & (zb < 2.0), F.mask, 0)
edge = (not a.bay) & (r > a.r - 250) & (r <= a.r) & (mk == 1); mk[edge] = 2          # a ring of forced cells closes the cut
if a.unforce: q = (F.mask == 2) & (r < a.unforce) & (netCDF4.Dataset(S / "sfincs_subgrid.nc")["z_zmin"][:].filled(np.nan) > -a.above); mk[q] = 1; print("unforced", q.sum())
shutil.copyfile(S / "sfincs.nc", D / "sfincs.nc")
with netCDF4.Dataset(D / "sfincs.nc", "a") as d:
    d["mask"][:] = mk
    if "snapwave_mask" in d.variables: d["snapwave_mask"][:] = 0
drop = ("inifile", "obsfile", "weirfile", "drnfile", "crsfile", "netsrcdisfile", "netamuamvfile", "netamprfile", "netampfile", "infiltration", "storecumprcp", "storeqdrain", "cdnrb", "cdwnd", "cdval", "dtwnd", "baro")
if a.wind: drop = tuple(k for k in drop if k not in ("netamuamvfile", "netampfile", "cdnrb", "cdwnd", "cdval", "dtwnd", "baro"))
kv = dict(x.split("=", 1) for x in a.sets); L = []
for l in (S / "sfincs.inp").read_text().splitlines():
    k = l.split("=")[0].strip()
    if k in kv or any(k.startswith(p) for p in drop): continue
    if k == "tstop": l = "tstop = 20121028 %02d0000" % int(a.hours)
    if k == "storevel": l = "storevel = 1"
    if k == "dtmapout": l = "dtmapout = 600"
    L.append(l)
L += [f"{k} = {v}" for k, v in kv.items()]; (D / "sfincs.inp").write_text("\n".join(L) + "\n")
print(a.name, "active", (mk > 0).sum(), "forced", (mk == 2).sum(), flush=True)
exe = Path(H / "hpc/production_engine.txt").read_text().strip(); env = dict(os.environ, OMP_NUM_THREADS=str(a.threads), OMP_STACKSIZE="512M")
rc = subprocess.run(["bash", "-c", f"ulimit -s unlimited; {exe} > sfincs.log 2>&1"], cwd=D, env=env).returncode
print(a.name, "rc", rc, subprocess.run("grep -E 'Total time  |Average time step' sfincs.log", shell=True, cwd=D, capture_output=True, text=True).stdout)
