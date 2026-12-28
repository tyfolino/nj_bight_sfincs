"""nj30 + Fairmount Dam + the 16 closed Cape Henlopen boundary cells -> a new run dir (nothing registered, sources untouched).
Dam: OSM way 46141890 (NID PA00897) + the Mound Dam to the Water Works; crest 3.07 m NAVD88 (crest.py: USGS 01474500 rating, zero flow at 5.52 ft gauge;
lidar.py reads 2.9-3.2 m along it); abutments 7.0 m, into ground above that at both ends."""
import csv, hashlib, os, shutil, sys
from pathlib import Path
import netCDF4, numpy as np
from pyproj import Transformer
H = Path("/cache/home/tpj8/nj_bight_sfincs"); HERE = Path(__file__).resolve().parent; sys.path.insert(0, str(H / "logs/mesh_buffer_2026-12-22"))
from faces import Faces
SRC = Path("/scratch/tpj8/sandy_nj30_2026-12-26/p4-nowaves+river-iv+struct-registry2012"); D = Path("/scratch/tpj8/sandy_nj30b_2026-12-27/p4-nowaves+river-iv+struct-registry2012-fairmount")
T = Transformer.from_crs(4326, 32618, always_xy=True); I = Transformer.from_crs(32618, 4326, always_xy=True)
# ---- the dam line
P = np.array([T.transform(*p) for p in [(-75.18823, 39.96759), (-75.18807, 39.96766), (-75.18787, 39.96764), (-75.18598, 39.96715), (-75.18465, 39.96681), (-75.18456, 39.96699), (-75.18365, 39.96676), (-75.18338, 39.96673)]])
ext = lambda a, b, L: b + (b - a) / np.hypot(*(b - a)) * L
rows = [(*ext(P[2], P[0], 40), 7.0), (*ext(P[2], P[0], 5), 7.0)] + [(*p, 3.07) for p in P[:5]] + [(*P[5], 6.6), (*P[6], 7.0), (*P[7], 7.4), (*ext(P[4], P[7], 40), 9.0)]
line = "fairmount_dam_PA00897\n%d 4\n" % len(rows) + "".join(f"{x:.1f} {y:.1f} {z:.2f} 1.2\n" for x, y, z in rows)
(HERE / "fairmount_dam.weir").write_text(line)
# ---- the run dir
if D.exists(): sys.exit(f"{D} exists")
D.mkdir(parents=True); skip = {"sfincs_map.nc", "sfincs_his.nc", "sfincs.log", "sfincs_log.txt", "engine.txt", "restart_history.txt", "sfincs.weir", "sfincs.nc", "sfincs.inp", "provenance.txt"}
for f in SRC.iterdir():
    if f.is_file() and f.name not in skip and not f.name.endswith(".rst"): os.link(f, D / f.name)
old = (SRC / "sfincs.weir").read_text(); (D / "sfincs.weir").write_text(old + ("" if old.endswith("\n") else "\n") + line); shutil.copyfile(SRC / "sfincs.inp", D / "sfincs.inp"); shutil.copyfile(SRC / "sfincs.nc", D / "sfincs.nc")
F = Faces(SRC / "sfincs.nc"); X, Y = T.transform(-75.0898, 38.8025); z = netCDF4.Dataset(SRC / "sfincs_subgrid.nc")["z_zmin"][:].filled(np.nan)
q = np.flatnonzero((F.mask == 2) & (np.hypot(F.x - X, F.y - Y) < 700) & (z > -8)); assert q.size == 16, q.size
with netCDF4.Dataset(D / "sfincs.nc", "a") as d: m = d["mask"][:]; m[q] = 1; d["mask"][:] = m
with open(HERE / "henlopen_closed_cells.csv", "w", newline="") as f:
    w = csv.writer(f); w.writerow(["face_nj30", "lon", "lat", "size_m", "lowest_ground_2012_m"]); [w.writerow([int(i), *(round(float(v), 6) for v in I.transform(F.x[i], F.y[i])), round(float(F.size[i])), round(float(z[i]), 2)]) for i in q]
G = Faces(D / "sfincs.nc"); print("mask before / after:", {k: (int((F.mask == k).sum()), int((G.mask == k).sum())) for k in (0, 1, 2, 3)}, "changed", int((F.mask != G.mask).sum()))
print("files:", sorted(f.name for f in D.iterdir())); print(line)
