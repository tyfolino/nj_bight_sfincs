"""Fairmount Dam's flow number on a small cut of the Schuylkill (nj30 cells and tables): steady river flows against the USGS rating (Q = C (H - 5.52 ft)^1.5, H at 01474500). usage: coef_test.py CD THREADS"""
import os, shutil, subprocess, sys
from pathlib import Path
import netCDF4, numpy as np
from pyproj import Transformer
H = Path("/cache/home/tpj8/nj_bight_sfincs"); sys.path.insert(0, str(H / "logs/mesh_buffer_2026-12-22"))
from faces import Faces
cd, th = sys.argv[1], sys.argv[2]; S = Path("/scratch/tpj8/sandy_nj30b_2026-12-27/p4-nowaves+river-iv+struct-registry2012-fairmount"); D = Path(f"/scratch/tpj8/boundary_levels_2026-12-27/dam_{cd}"); shutil.rmtree(D, ignore_errors=True); D.mkdir(parents=True)
T = Transformer.from_crs(4326, 32618, always_xy=True); F = Faces(S / "sfincs.nc"); lo, la = Transformer.from_crs(32618, 4326, always_xy=True).transform(F.x, F.y); z = netCDF4.Dataset(S / "sfincs_subgrid.nc")["z_zmin"][:].filled(np.nan)
mk = np.where((lo > -75.27) & (lo < -75.165) & (la > 39.945) & (la < 40.09) & (z < 9), F.mask, 0); mk[(mk > 0)] = 1; mk[(mk == 1) & (la < 39.9465) & (z < -1)] = 2
os.link(S / "sfincs_subgrid.nc", D / "sfincs_subgrid.nc"); shutil.copyfile(S / "sfincs.nc", D / "sfincs.nc")
with netCDF4.Dataset(D / "sfincs.nc", "a") as d: d["mask"][:] = mk
L = (H / "logs/fairmount_dam_2026-12-27/fairmount_dam.weir").read_text().splitlines(); (D / "sfincs.weir").write_text("\n".join(L[:2] + [" ".join(l.split()[:3] + [cd]) for l in L[2:]]) + "\n")
x, y = T.transform(-75.1881, 39.9685); (D / "sfincs.src").write_text(f"{x:.1f} {y:.1f}\n"); (D / "sfincs.dis").write_text("0 354\n28800 354\n30600 813\n57600 813\n")
bx, by = T.transform(-75.185, 39.944); (D / "sfincs.bnd").write_text(f"{bx:.1f} {by:.1f}\n{bx + 50:.1f} {by:.1f}\n"); (D / "sfincs.bzs").write_text("0 1.0 1.0\n57600 1.0 1.0\n")
keep = ("alpha", "huthresh", "advection", "coriolis", "viscosity", "nuvisc", "rhoa", "rhow", "latitude", "btfilter", "epsg", "qtrfile", "sbgfile", "storevel"); inp = [l for l in (S / "sfincs.inp").read_text().splitlines() if l.split("=")[0].strip() in keep]
(D / "sfincs.inp").write_text("\n".join(inp + ["tref = 20121028 000000", "tstart = 20121028 000000", "tstop = 20121028 160000", "dtmapout = 1800", "dthisout = 0", "zsini = 1.0", "weirfile = sfincs.weir", "srcfile = sfincs.src", "disfile = sfincs.dis", "bndfile = sfincs.bnd", "bzsfile = sfincs.bzs"]) + "\n")
rc = subprocess.run(["bash", "-c", f"ulimit -s unlimited; {(H / 'hpc/production_engine.txt').read_text().strip()} > sfincs.log 2>&1"], cwd=D, env=dict(os.environ, OMP_NUM_THREADS=th, OMP_STACKSIZE="512M")).returncode
log = (D / "sfincs.log").read_text(); print(f"Cd {cd}: rc {rc}, active {(mk > 0).sum()}, forced {(mk == 2).sum()},", *[l.strip() for l in log.splitlines() if "structure u/v" in l or "Total time  " in l])
px, py = T.transform(-75.1865, 39.9705); w = int(np.argmin(np.where((mk > 0) & (z < -2), np.hypot(F.x - px, F.y - py), 1e12))); qx, qy = T.transform(-75.1815, 39.9640); v = int(np.argmin(np.where((mk > 0) & (z < -2), np.hypot(F.x - qx, F.y - qy), 1e12)))
with netCDF4.Dataset(D / "sfincs_map.nc") as m:
    t = np.asarray(m["time"][:]) / 3600; pool = np.array([float(m["zs"][i, w]) for i in range(len(t))]); tail = np.array([float(m["zs"][i, v]) for i in range(len(t))])
print("  pool, hourly:", np.round(pool[::2], 2).tolist())
for q, h in ((354, 8), (813, 16)):
    i = np.argmin(abs(t - h)); print(f"  Q {q}: pool {pool[i]:.2f} m, below {tail[i]:.2f}; USGS rating {3.07 + (q / 603) ** (2 / 3):.2f}; still rising {pool[i] - pool[i - 2]:+.3f} m/h")
