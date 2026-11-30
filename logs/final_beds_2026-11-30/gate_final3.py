"""POST-BUILD gate for the 2.0.2 final beds (run_final_beds.slurm; after a build, before any face z / staging).

    python -I gate_final3.py 2012     # exit 0 pass; 3 a river lip (11-29 gate); 4 the built table != the prediction
    python -I gate_final3.py 2026     # the 11-29 gate re-run on _subgrid_nj2_2026_final2 (it is not rebuilt)

2012: (1) the BUILT _subgrid_nj2_2012_final3 must equal the table w2_predict_final3.py predicted (out/
predict_final3_2012.npz) on every ACTIVE face (z_zmin, z_zmax, z_volmax) and every link between active faces (uv_zmin):
everything checked before the build (w4_prebuild_checks.py: connectivity, the method-difference set, raise-only /
lower-only) and the registered fingerprint then hold for the built bed; (2) the 11-29 river gate
(logs/bed_fixes_2026-11-29/post_build_gate.py boxes, base = _subgrid_nj2_2012) on the built table.
"""
import sys
from pathlib import Path

import netCDF4
import numpy as np

REPO = Path("/cache/home/tpj8/nj_bight_sfincs")
sys.path.insert(0, str(REPO / "logs/bed_fixes_2026-11-29"))
import post_build_gate as G  # noqa: E402

E = REPO / "experiments"
OUT = REPO / "logs/final_beds_2026-11-30/out"
bed = sys.argv[1]
if bed == "2012":
    SUB, BASE, TPL = E / "nj2w_bed2012/_subgrid_nj2_2012_final3", E / "nj2w_bed2012/_subgrid_nj2_2012", \
        E / "nj2w_bed2012/_template_sealed/sfincs.nc"
elif bed == "2026":
    SUB, BASE, TPL = E / "nj2w_bed2026/_subgrid_nj2_2026_final2", E / "nj2w_bed2026/_subgrid_nj2_2026", \
        E / "nj2w_bed2026/_template_sealed/sfincs.nc"
else:
    sys.exit(f"bed {bed}?")
mask, nm, nmu, lon, lat = G.load_mesh(TPL)
act = mask > 0
with netCDF4.Dataset(SUB / "sfincs_subgrid.nc") as s:
    t = {k: s[k][:].filled(np.nan) for k in ("z_zmin", "z_zmax", "z_volmax", "uv_zmin")}
rc = 0
if bed == "2012":
    p = np.load(OUT / "predict_final3_2012.npz")
    with netCDF4.Dataset(E / "nj2w_bed2012/_subgrid_nj2_2012_final2/sfincs_subgrid.nc") as s:
        want = {k: s[k][:].filled(np.nan) for k in ("z_zmax", "z_volmax")}
    for k in ("z_zmax", "z_volmax"):
        want[k][p["chg_f"]] = p[f"new_{k}"]
    want["z_zmin"] = p["z_zmin_full"]
    want["uv_zmin"] = p["uv_zmin_full"]
    link_act = act[nm] & act[nmu]
    for k in ("z_zmin", "z_zmax", "z_volmax", "uv_zmin"):
        sel = link_act if k == "uv_zmin" else act
        a, b = t[k][sel], want[k][sel]
        same = (a == b) | (np.isnan(a) & np.isnan(b))
        n = int((~same).sum())
        print(f"   built vs predicted {k:9s}: {n} of {sel.sum():,} differ" + ("" if n == 0 else
              f" 🔴 max |d| {np.nanmax(np.abs(a[~same] - b[~same])):.4f}"))
        if n:
            rc = 4
    print("   built table = the prediction (predicted fingerprint holds)" if rc == 0 else
          "   🔴 the built table is NOT the predicted one: do not stage; re-run w2/w4 on the built table")
print(f"post-build river gate on {SUB.name} (base {BASE.name})")
C = G.connect(t["z_zmin"].astype("f8"), t["uv_zmin"].astype("f8"), mask, nm, nmu)
bad = G.gate(t["z_zmin"].astype("f8"), C, mask, lon, lat, G.base_zmin(BASE))
print("   PASS" if not bad else f"   🔴 FAIL: {bad} box(es) with a lip")
sys.exit(rc or (3 if bad else 0))
