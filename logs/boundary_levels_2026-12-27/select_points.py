"""Step 1. The repo's own save-point rule (scripts/build_naccs_boundary.py: within 2 km of a forced cell, always wet, >= 8 m on the open coast) on the nj30 line with its shore end moved 3 km.
Writes /scratch/tpj8/boundary_levels_2026-12-27/naccs_sandy_nj3r.nc (the name is the builder's); data/ is not touched."""
import sys
from pathlib import Path
import numpy as np
R = Path(__file__).resolve().parents[2]; sys.path[:0] = [str(R), str(R / "scripts"), str(R / "logs/mesh_buffer_2026-12-22")]
import pyproj  # noqa
import build_naccs_boundary as B
from faces import Faces
W = Path("/scratch/tpj8/boundary_levels_2026-12-27"); F = Faces("/scratch/tpj8/rebuild_nj30_2026-12-22/t2012/sfincs.nc"); m = F.mask.copy(); e = np.load("/scratch/tpj8/henlopen_bed_2026-12-27/mask_shift3000.npy"); m[e[:, 0]] = e[:, 1]
np.savez(W / "line.npz", mask=m, x=F.x, y=F.y, size=F.size); print("forced", (m == 2).sum())
H = Path(__file__).resolve().parent / "naccs"; B.NACCS = H; B.PARSE_CACHE = H / "parsed.npz"; B.VDATUM_CACHE = H / "vdatum.csv"; B.OUTDIR = W
sys.argv = ["build", "--domain", "nj3r", "--mesh", str(W / "line.npz")]; sys.exit(B.main())
