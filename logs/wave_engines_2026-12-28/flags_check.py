"""The wave flags a waves-on arm on nj30_bed2012 gets from the redrawn area: the model's own add_waves on a throw-away copy, against the hand-patched mesh of the engine test."""
import shutil, sys
from pathlib import Path
import netCDF4, numpy as np
import run_experiments as rx
from hydromt_sfincs import SfincsModel
from nj_sfincs import model
from nj_sfincs.config import BaseConfig
from nj_sfincs.experiments import EXPERIMENTS_BY_DOMAIN as E
from dataclasses import replace
D = Path(sys.argv[1]); shutil.rmtree(D, ignore_errors=True); shutil.copytree(rx.TEMPLATE, D, ignore=shutil.ignore_patterns("subgrid")); b = BaseConfig()
w = replace(E["nj3r_bed2012b"]["p4-premier+river-iv+struct-registry2012"].waves, wavemaker_line=Path("data/nj30_design/wavemaker/nj30_wavemaker_2012_5m_mhw_snapbeach.geojson").resolve())
sf = SfincsModel(str(D), data_libs=b.data_libs, mode="r+"); sf.read(); model.add_waves(w, b, sf); new = np.asarray(sf.quadtree_grid.data["snapwave_mask"].values).astype(int)
with netCDF4.Dataset("/scratch/tpj8/engine_gate/wave_engines_2026-12-28/stage/p4-premier+river-iv+struct-registry2012/sfincs.nc") as d: hand, f, z, x, y, ff = (np.asarray(d[v][:]) for v in ("snapwave_mask", "mask", "z", "mesh2d_face_x", "mesh2d_face_y", "mesh2d_face_faces"))
on = np.loadtxt("logs/sandy_nj30c_2026-12-27/mask_shift3000.csv", delimiter=",", skiprows=1, usecols=(0,), dtype=int); on = on[f[on] > 0]
print("wave cells by flag", {k: int((new == k).sum()) for k in (0, 1, 2)}, "| Cape cells with waves", int((new[on] > 0).sum()), "of", len(on)); k = np.flatnonzero(new != hand); print("differs from the hand-patched test mesh in", len(k), "cells: waves added", int((new[k] > hand[k]).sum()), "removed", int((new[k] < hand[k]).sum()), "| of these bed below 0:", int((z[k] < 0).sum()), "| near the cape", int((np.hypot(x[k] - 492000, y[k] - 4293000) < 6000).sum()))
ff = ff.astype(float); nb = np.where(np.isfinite(ff) & (ff >= 0) & (ff < len(f)), ff, -1).astype(int); wet = (f > 0) & (z < -1); g = (new > 0) & ((nb >= 0) & wet[nb] & (new[nb] == 0)).any(1); print("wave cells beside deeper flow water without waves:", int(g.sum()), "(34 known: Rockaway Inlet, C&D canal, Arthur Kill); near the cape", int((g & (np.hypot(x - 492000, y - 4293000) < 6000)).sum()))
shutil.rmtree(D)
