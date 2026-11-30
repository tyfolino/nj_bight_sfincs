"""The paper's SLR ladder boundary files (2026-11-30; paper audit A5 "recommended design", user decision D3).

ONE rule for every rung: boundary = the NOAA-cuts tide at the 244 nj2 support points at offset 0 (EC2015 at the 215
sea points, NOAA constants at the Hell Gate / Hudson cuts; VDatum LMSL->NAVD88 per point, NTDE 1983-2001; no Sa / Ssa;
``logs/noaa_cuts_2026-11-23/make_tide_noaacuts.py``) + ONE uniform offset s. Each file here is that p000 file with
``zs += s`` and nothing else (netCDF4 copy: same variables, encodings, times, stations, x / y).

    s (m above the 1983-2001 tidal datum epoch)   tag
    0.000   the validation rung (NOAA / VDatum datums are on this epoch)         p000
    0.233   "today": STAP 2025 central, Atlantic City, interpolated to 2026      p023_stap2026
    0.459   STAP 2050 central (all scenarios)                                    p046_stap2050
    0.610   +2 ft (~STAP 2070 central)                                           p061
    0.939   STAP 2100 central, SSP2-4.5                                          p094_stap2100
    1.220   +4 ft (~STAP 2100 SSP2-4.5 upper likely bound, 1.17 + 0.059)        p122

STAP-2026, the arithmetic (Kopp et al. 2025, NJ STAP; text extract logs/poster_audit_2026-11-15/stap2025_report_text.txt):
  Table B2 (Atlantic City, m above the 1995-2014 "2005" baseline, ~50 % row, across scenarios): 2020 = 0.12, 2030 = 0.21
  linear to 2026:  0.12 + (2026 - 2020) / (2030 - 2020) x (0.21 - 0.12) = 0.12 + 0.6 x 0.09 = 0.174 m above 2005
  Table 4: the current NTDE (1983-2001) sits 0.059 m BELOW the 2005 baseline, so
  STAP-2026 above NTDE = 0.174 + 0.059 = 0.233 m.
(The other STAP rungs use the same +0.059: 0.40 + 0.059 = 0.459, 0.88 + 0.059 = 0.939; logs/slr_stap_2026-11-15/.)

Checks: the four rungs that exist on scratch (``.../tide/nj2_noaacuts/``) are reproduced to <= 1e-12 m.

    python logs/paper_runs_2026-11-30/slr/make_tide_slr_paper.py
"""

import hashlib
import shutil
import sys
from pathlib import Path

import netCDF4
import numpy as np

SRC_DIR = Path("/scratch/tpj8/nj_bight_sfincs_data/modern_2026/derived/tide/nj2_noaacuts")
P000 = SRC_DIR / "sfincs_netbndbzsbzifile_tide_noaacuts_nj2_p000.nc"
ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / "data" / "nj2_design" / "tide_slr_2026-11-30"

STAP_2020, STAP_2030 = 0.12, 0.21  # Table B2, Atlantic City, ~50 %, m above 2005
NTDE_TO_2005 = 0.059  # Table 4
STAP_2026 = round(STAP_2020 + (2026 - 2020) / (2030 - 2020) * (STAP_2030 - STAP_2020) + NTDE_TO_2005, 3)
assert STAP_2026 == 0.233, STAP_2026

RUNGS = {
    "p000": 0.0,
    "p023_stap2026": STAP_2026,
    "p046_stap2050": 0.459,
    "p061": 0.61,
    "p094_stap2100": 0.939,
    "p122": 1.22,
}


def md5(p):
    return hashlib.md5(Path(p).read_bytes()).hexdigest()


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    print(f"source {P000} md5 {md5(P000)}")
    with netCDF4.Dataset(P000) as s0:
        assert float(s0.getncattr("offset_m")) == 0.0
        z0 = s0["zs"][:].filled(np.nan)
    for tag, s in RUNGS.items():
        out = OUT / f"sfincs_netbndbzsbzifile_tide_noaacuts_nj2_{tag}.nc"
        tmp = out.with_name(out.name + ".tmp")
        shutil.copyfile(P000, tmp)
        with netCDF4.Dataset(tmp, "r+") as d:
            d["zs"][:] = z0 + s
            d.setncattr("offset_m", s)
            d.setncattr("source", d.getncattr("source").replace("+ 0.0 m", f"+ {s} m")
                        + f" || PAPER SLR LADDER (2026-11-30): p000 + {s} m, logs/paper_runs_2026-11-30/slr/"
                        "make_tide_slr_paper.py")
        tmp.replace(out)
        with netCDF4.Dataset(out) as d:
            dz = d["zs"][:].filled(np.nan) - z0
        assert np.allclose(dz, s, atol=1e-12, rtol=0), (tag, np.nanmin(dz), np.nanmax(dz))
        ref = SRC_DIR / out.name
        if tag != "p000" and ref.exists():
            with netCDF4.Dataset(ref) as r:
                err = float(np.nanmax(np.abs(r["zs"][:].filled(np.nan) - (z0 + s))))
            print(f"  {tag}: s = {s:.3f}; vs scratch {ref.name}: max |diff| {err:.1e} m")
            assert err <= 1e-12
        else:
            print(f"  {tag}: s = {s:.3f} (no scratch twin)")
        print(f"    wrote {out.relative_to(ROOT)} md5 {md5(out)}")


if __name__ == "__main__":
    sys.exit(main())
