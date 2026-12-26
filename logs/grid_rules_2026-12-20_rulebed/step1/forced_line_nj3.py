"""Step 1 (first): the Model 3.0 forced sea line, written before anything reads it.

    waterlevel_line_nj3.csv = nj2's deposited line (data/nj2_design/waterlevel_line_nj2.csv) with NACCS save point
    11325 inserted between sp_5751 and sp_5754 (the old segment crossed the Barnegat Inlet ebb shoal; user 12-19,
    forcing/REPORT.md). The row carries sp_11325's OWN Sandy peak (NACCS record max, MSL, as every other row).

Every later step reads the line through `nj3_domain()` below, i.e. D.NJ3 with this file as `waterlevel_line`
(the Fable review 12-19 found steps 1b-1d reading nj2's file).

    PYTHONPATH=$PWD python logs/grid_rules_2026-12-20_rulebed/step1/forced_line_nj3.py
"""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
LINE = Path(__file__).resolve().parent / "out_c" / "waterlevel_line_nj3.csv"


def nj3_domain():
    """D.NJ3 with the 3.0 forced line (the sea polygon and every distance-to-line rule follow it)."""
    from nj_sfincs import domain as D

    return replace(D.NJ3, waterlevel_line=LINE)


if __name__ == "__main__":
    src = ROOT / "data/nj2_design/waterlevel_line_nj2.csv"
    lines = src.read_text().splitlines()
    nz = np.load(ROOT / "data/nj2_design/naccs/_sandy_parsed_nj2.npz", allow_pickle=True)
    wl = nz["wl"].astype("float64")
    wl[wl < -9000] = np.nan
    j = int(np.where(nz["sp"] == 11325)[0][0])
    lo, la, dep, pk = float(nz["lon"][j]), float(nz["lat"][j]), float(nz["depth"][j]), float(np.nanmax(wl[j]))
    j51 = int(np.where(nz["sp"] == 5751)[0][0])  # convention check: the deposited row's peak is the record max
    row51 = next(x for x in lines if x.startswith("sp_5751,")).split(",")
    assert abs(float(row51[5]) - np.nanmax(wl[j51])) < 0.001, "sandy_peak_msl_m convention changed"
    hdr = ("# nj3 (Model 3.0) FORCED SEA LINE (2026-12-19, user decision): nj2's deposited line + NACCS save point 11325\n"
           "# inserted between sp_5751 and sp_5754: that segment crossed the Barnegat Inlet ebb shoal (31 forced cells at\n"
           "# -4.4..-5.8 m, inside the breaker zone); via 11325 the shallowest bed on the line there is -11.3 m\n"
           "# (logs/grid_rules_2026-12-20_rulebed/forcing/REPORT.md, step1/forced_line_nj3.py). Everything else unchanged.\n")
    out, done = [], False
    for ln in lines:
        out.append(ln)
        if ln.startswith("sp_5751,"):
            out.append(f"sp_11325,{lo:.5f},{la:.5f},11325,{dep:.2f},{pk:.3f},"
                       f"{dep:.1f} m; inserted 2026-12-19 off the Barnegat ebb shoal")
            done = True
    assert done
    LINE.parent.mkdir(exist_ok=True)
    LINE.write_text(hdr + "\n".join(out) + "\n")
    n = sum(1 for x in lines if x and not x.startswith(("#", "name")))
    print(f"waterlevel_line_nj3.csv: nj2's {n} rows + sp_11325 ({lo:.4f}, {la:.4f}, depth {dep:.1f} m, peak {pk:.3f} m)")
