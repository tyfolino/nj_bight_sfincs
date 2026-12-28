"""nj30 + shore end of the ocean line moved 3 km + levels interpolated along the line + Fairmount Dam with flow number 1.2 -> a new run dir (nothing registered, sources untouched)."""
import os, shutil, sys
from pathlib import Path
import netCDF4, numpy as np
H = Path("/cache/home/tpj8/nj_bight_sfincs"); sys.path.insert(0, str(H / "logs/mesh_buffer_2026-12-22"))
from faces import Faces
SRC = Path("/scratch/tpj8/sandy_nj30_2026-12-26/p4-nowaves+river-iv+struct-registry2012"); D = Path("/scratch/tpj8/sandy_nj30c_2026-12-27/p4-nowaves+river-iv+struct-registry2012-fairmount"); BND = "sfincs_netbndbzsbzifile.nc"
if D.exists(): sys.exit(f"{D} exists")
D.mkdir(parents=True); skip = {"sfincs_map.nc", "sfincs_his.nc", "sfincs.log", "sfincs_log.txt", "engine.txt", "restart_history.txt", "sfincs.weir", "sfincs.nc", "sfincs.inp", "provenance.txt", BND}
for f in SRC.iterdir():
    if f.is_file() and f.name not in skip and not f.name.endswith(".rst"): os.link(f, D / f.name)
line = (H / "logs/fairmount_dam_2026-12-27/fairmount_dam.weir").read_text(); assert line.count(" 1.2\n") == 11
old = (SRC / "sfincs.weir").read_text(); (D / "sfincs.weir").write_text(old + ("" if old.endswith("\n") else "\n") + line)
for f in ("sfincs.inp", "sfincs.nc"): shutil.copyfile(SRC / f, D / f)
shutil.copyfile("/scratch/tpj8/boundary_levels_2026-12-27/bnd_smooth.nc", D / BND)
e = np.load("/scratch/tpj8/henlopen_bed_2026-12-27/mask_shift3000.npy")
with netCDF4.Dataset(D / "sfincs.nc", "a") as d: m = d["mask"][:]; m[e[:, 0]] = e[:, 1]; d["mask"][:] = m; sm = np.asarray(d["snapwave_mask"][:]) if "snapwave_mask" in d.variables else None
np.savetxt(Path(__file__).parent / "mask_shift3000.csv", e, fmt="%d", delimiter=",", header="face_nj30,flag", comments="")
F, G = Faces(SRC / "sfincs.nc"), Faces(D / "sfincs.nc"); on = (F.mask == 0) & (G.mask > 0); print("mask before / after:", {k: (int((F.mask == k).sum()), int((G.mask == k).sum())) for k in (0, 1, 2, 3)}, "changed", int((F.mask != G.mask).sum()), "switched on", on.sum())
if sm is not None: print("wave flags on the cells switched on:", dict(zip(*[v.tolist() for v in np.unique(sm[on], return_counts=True)])))
print("files:", sorted(f.name for f in D.iterdir()))
