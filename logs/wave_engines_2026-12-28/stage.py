"""Stage waves-on Sandy on the frozen nj30 (2012 bed) in the test folder, not in experiments/: the arm is not registered (the running Sandy job guards experiments.py).
The registered waves-off arm + the 12-21 waves (nj3r_bed2012b premier) with the wavemaker line rebuilt on nj30. Then `trim/sfincs.nc`: the same with no waves in Delaware Bay."""
import os, shutil
from dataclasses import replace
from pathlib import Path
import netCDF4, numpy as np
from pyproj import Transformer
import run_experiments as rx
from nj_sfincs.config import BaseConfig
from nj_sfincs.experiments import EXPERIMENTS_BY_DOMAIN as E
G = Path("/scratch/tpj8/engine_gate/wave_engines_2026-12-28"); S = G / "stage"; S.mkdir(parents=True, exist_ok=True); A = "p4-premier+river-iv+struct-registry2012"
nw = E["nj30_bed2012"]["p4-nowaves+river-iv+struct-registry2012"]; w = E["nj3r_bed2012b"][A].waves
arm = replace(nw, name=A, description="Waves-on Sandy on nj30, for the engine comparison of 12-28 (test folder only)",
              waves=replace(w, wavemaker_line=Path("data/nj30_design/wavemaker/nj30_wavemaker_2012_5m_mhw_snapbeach.geojson").resolve()))
if not (S / A / ".staged").exists():
    if (S / A).exists(): shutil.rmtree(S / A)
    src = rx.EXP_ROOT / nw.subgrid_from; lk = S / nw.subgrid_from
    if not lk.exists(): lk.symlink_to(Path(src).resolve())
    rx.EXPERIMENTS[A] = arm; rx.EXP_ROOT = S; print("staged", rx.prepare_experiment(A, BaseConfig())); (S / A / ".staged").touch()
f = S / A / "sfincs.nc"; CSV = "logs/sandy_nj30c_2026-12-27/mask_shift3000.csv"
# The wave area (ocean-connected water + 1 km) was drawn before the 3 km shift at Cape Henlopen: give the cells switched on there their waves (all lie in the rule's area once the line moved).
with netCDF4.Dataset(f, "r+") as d:
    on = np.loadtxt(CSV, delimiter=",", skiprows=1, usecols=(0,), dtype=int); v = d["snapwave_mask"]; m = np.asarray(v[:]); on = on[(np.asarray(d["mask"][:])[on] > 0) & (m[on] == 0)]; print("Cape Henlopen: waves switched on in", len(on), "cells"); m[on] = 1; v[:] = m
T = S / "trim_sfincs.nc"; shutil.copy2(f, T); os.chmod(T, 0o644)
with netCDF4.Dataset(T, "r+") as d:
    x, y = np.asarray(d["mesh2d_face_x"][:]), np.asarray(d["mesh2d_face_y"][:]); lon, lat = Transformer.from_crs(32618, 4326, always_xy=True).transform(x, y)
    # the capes' line, Cape May Point to Cape Henlopen, extended straight; west of -74.9 (-74.84 above 39.06 N for the Dennis Creek shore, -74.55 above 39.8 N for the upper river) and north of the line = Delaware Bay and River
    line = 38.932 + (lon + 74.96) * (38.932 - 38.804) / (-74.96 + 75.09); bay = (lat > line) & (lat < 40.3) & ((lon < -74.9) | ((lat > 39.06) & (lon < -74.84)) | ((lat > 39.8) & (lon < -74.55)))
    v = d["snapwave_mask"]; m = np.asarray(v[:]); print("wave cells", {int(k): int((m == k).sum()) for k in np.unique(m)}, "| turned off in the bay", int((bay & (m > 0)).sum()), "of them boundary", int((bay & (m == 2)).sum())); m2 = np.where(bay, 0, m); v[:] = m2.astype(m.dtype)
    fl = np.asarray(d["mask"][:]); z = np.asarray(d["z"][:]); s = np.loadtxt("logs/sandy_nj30c_2026-12-27/mask_shift3000.csv", delimiter=",", skiprows=1, usecols=(0,), dtype=int); on = s[fl[s] > 0]
    print("Cape Henlopen cells switched on:", len(on), "with waves", int((m[on] > 0).sum()), "| without, bed below 0:", int(((m[on] == 0) & (z[on] < 0)).sum()))
    ff = np.asarray(d["mesh2d_face_faces"][:], dtype=float); wet = (fl > 0) & (z < -1); nb = np.where(np.isfinite(ff) & (ff >= 0) & (ff < len(m)), ff, -1).astype(int)
    for n, q in (("full", m), ("trim", m2)): k = (q > 0) & ((nb >= 0) & wet[nb] & (q[nb] == 0)).any(1); j = np.flatnonzero(k & ~((np.abs(lat - line) < .02) & (lon < -74.9))); u, c = np.unique(np.round(np.c_[lon[j], lat[j]] / .05) * .05, axis=0, return_counts=True); print("   where:", [(round(float(a), 2), round(float(b), 2), int(q)) for (a, b), q in zip(u, c)]); print(n, "wave cells beside deeper flow water without waves:", int(k.sum()), "of them off the capes' line", int((k & ~((np.abs(lat - line) < .02) & (lon < -74.9))).sum()))
