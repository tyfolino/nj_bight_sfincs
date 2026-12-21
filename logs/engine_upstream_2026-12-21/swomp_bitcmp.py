"""Bit-for-bit comparison of SFINCS runs (the swomp port's acceptance, README §6).

    python logs/engine_upstream_2026-12-21/swomp_bitcmp.py <ref_dir> <dir> [<dir> ...]

Pass = every variable of sfincs_his.nc and sfincs_map.nc byte-identical (NaNs in the same
places) except the timing variables, every restart file byte-identical (same names), and
the same SnapWave `iteration ... error` lines in sfincs.log. Exit 0 when every dir passes.
(After logs/snapwave_wavefront_2026-10-29/toy_compare.py, generalised to any pair.)
"""

import filecmp
import re
import sys
from pathlib import Path

import netCDF4
import numpy as np

TIMING = {"total_runtime", "average_dt"}
ITER = re.compile(r"^\s*iteration\s+\d+\s+error\s*=.*$", re.M)


def same_vars(a: Path, b: Path) -> tuple[list[str], int]:
    bad = []
    n = 0
    with netCDF4.Dataset(a) as A, netCDF4.Dataset(b) as B:
        if set(A.variables) != set(B.variables):
            return [f"{a.name}: variable sets differ: {set(A.variables) ^ set(B.variables)}"], 0
        for v in A.variables:
            if v in TIMING:
                continue
            n += 1
            x, y = np.ma.getdata(A[v][:]), np.ma.getdata(B[v][:])
            if x.shape != y.shape or x.dtype != y.dtype or x.tobytes() != y.tobytes():
                if x.shape == y.shape and x.dtype.kind == "f":
                    d = np.abs(x.astype(float) - y.astype(float))
                    nd = int(np.count_nonzero(~((x == y) | (np.isnan(x) & np.isnan(y)))))
                    msg = f"max |Δ| {np.nanmax(d):.3e}, {nd} of {x.size} values differ"
                else:
                    msg = "shape/type/values"
                bad.append(f"{a.name}:{v} ({msg})")
    return bad, n


def compare(ref: Path, d: Path) -> list[str]:
    bad: list[str] = []
    nv = 0
    for f in ("sfincs_his.nc", "sfincs_map.nc"):
        if not (ref / f).exists() or not (d / f).exists():
            bad.append(f"{f} missing")
            continue
        b, n = same_vars(ref / f, d / f)
        bad += b
        nv += n
    rst_ref = sorted(p.name for p in ref.glob("*.rst"))
    rst = sorted(p.name for p in d.glob("*.rst"))
    if rst != rst_ref:
        bad.append(f"restart files differ in name: {rst_ref} vs {rst}")
    for r in rst_ref:
        if (d / r).exists() and not filecmp.cmp(ref / r, d / r, shallow=False):
            bad.append(f"{r} differs")
    it_ref = ITER.findall((ref / "sfincs.log").read_text(errors="replace"))
    it = ITER.findall((d / "sfincs.log").read_text(errors="replace"))
    if it != it_ref:
        bad.append(f"SnapWave iteration lines differ ({len(it_ref)} vs {len(it)})")
    print(
        f"{ref.name} vs {d.name}: {'BIT-IDENTICAL' if not bad else 'DIFFERS'}"
        f"  ({nv} variables, {len(it_ref)} iteration lines, {len(rst_ref)} restart files)"
    )
    for b in bad[:10]:
        print("     ", b)
    return bad


def main() -> int:
    if len(sys.argv) < 3:
        print(__doc__)
        return 2
    ref = Path(sys.argv[1])
    fails = sum(bool(compare(ref, Path(d))) for d in sys.argv[2:])
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
