"""One TEST mesh of nj3r with another refinement file -> <outdir>/sfincs.nc + mesh.json. Registers and freezes nothing.

    NJ_DOMAIN=nj3r python build_mesh.py <refinement.geojson> <outdir> [--box W S E N]

The recipe of the audited nj3r build (logs/grid_rules_2026-12-20_rulebed/nj3r_build/frame_mask_nj3r.py = the repo freeze):
frame, refinement gate, face z, the real mask + boundary code. A domain-invariant failure is recorded, not fatal.
--box (lon / lat): a smoke mesh of that box, its invariants mean nothing.
"""

import argparse
import json
import time
import traceback
from pathlib import Path

import nj_sfincs  # noqa: F401  (pyproj before hydromt_sfincs)

import geopandas as gpd
import numpy as np
import shapely
from hydromt_sfincs import SfincsModel

from nj_sfincs import domain as D
from nj_sfincs import model, premier
from nj_sfincs.config import BaseConfig

ap = argparse.ArgumentParser()
ap.add_argument("refinement", type=Path)
ap.add_argument("out", type=Path)
ap.add_argument("--box", type=float, nargs=4)
a = ap.parse_args()
dom, base, t0 = D.active(), BaseConfig(), time.time()
assert dom.name == "nj3r", dom.name
assert "engine_gate" in a.out.resolve().parts, "test meshes live under /scratch/tpj8/engine_gate/"
a.out.mkdir(parents=True, exist_ok=True)

sf = SfincsModel(data_libs=base.data_libs, root=str(a.out), mode="w+")
frame = model.frame_region_file(base.region, dom.frame_regions, a.out)
ref = gpd.read_file(a.refinement)
if a.box:
    b = shapely.box(*a.box)
    frame = a.out / "smoke_box.geojson"
    gpd.GeoDataFrame(geometry=[b], crs=4326).to_file(frame)
    ref = ref[ref.intersects(gpd.GeoSeries([b], crs=4326).to_crs(ref.crs).iloc[0])]
print(f"{a.refinement.name}: {len(ref):,} rows", flush=True)
model.create_quadtree_frame(sf, region={"geom": str(frame)}, res=base.base_res, rotated=base.rotated, crs=base.crs,
                            refinement_polygons=ref, elevation_list=base.gate_elevation(), pad_cells=dom.frame_pad_cells)  # fmt: skip
print(f"grid {sf.quadtree_grid.data.grid.n_face:,} faces, {time.time() - t0:.0f} s", flush=True)
sf.quadtree_elevation.create(elevation_list=base.coarse_elevation(), buffer_cells=0, nrmax=2000)
inv = "PASS"
try:
    model.apply_mask_and_boundary(base, sf)
except Exception as e:  # noqa: BLE001 — a result to report, the mask is already set
    inv = f"FAILED {type(e).__name__}: {str(e)[:1500]}"
    traceback.print_exc()
sf.quadtree_grid.write()
g = sf.quadtree_grid.data
lev, mask = g["level"].values, g["mask"].values
fx, fy = model._face_xy(sf)
rep = dict(refinement=str(a.refinement), faces=int(lev.size), by_level=np.bincount(lev.astype(int))[1:].tolist(),
           mask={str(k): int((mask == k).sum()) for k in range(4)}, invariants=inv,
           arms={r.name: int((r.contains(fx, fy) & (mask == 2)).sum()) for r in dom.boundary_arms},
           fingerprint=str(premier.domain_fingerprint(a.out)), seconds=round(time.time() - t0))  # fmt: skip
rep["same_as_frozen_nj3r"] = premier.domain_fingerprint(a.out) == premier.EXPECTED["nj3r"]
(a.out / "mesh.json").write_text(json.dumps(rep, indent=1))
print(json.dumps(rep, indent=1))
