"""Do our readers read the UPSTREAM engine's output? (engine update, 2026-12-21)

    python reader_check.py <upstream gate dir> <reference gate dir (our engine, same inputs)>

Read-only. Prints:
  1. map / his inventory diff: variables only in one, dims or dtype changed, time units;
  2. nj_sfincs.premier.output_complete on the upstream dir;
  3. hydromt read_results (what validate uses): which keys come back, point_zs station names,
     validate.core.his_series / his_bed on the first station;
  4. restart files: names against nj_sfincs.restart.RST_RE, readable_until / last_time_s on map + his;
  5. sfincs.log: warnings about keys (deprecated / unknown / alias) and the SnapWave call lines' format
     (log_calls.py's regex).
Each check prints OK / DIFF / FAIL and never raises.
"""

from __future__ import annotations

import re
import sys
import traceback
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))
import netCDF4 as nc  # noqa: E402

import nj_sfincs  # noqa: E402,F401  (pyproj before hydromt_sfincs)

U, R = Path(sys.argv[1]), Path(sys.argv[2])


def inv(fn: Path) -> dict:
    with nc.Dataset(fn) as d:
        out = {
            v: (d[v].dimensions, str(d[v].dtype), getattr(d[v], "units", None))
            for v in d.variables
        }
        dims = {k: len(x) for k, x in d.dimensions.items()}
    return out, dims


def step(title, fn):
    print(f"\n== {title}")
    try:
        fn()
    except Exception:  # noqa: BLE001
        print("   FAIL:")
        traceback.print_exc(limit=4, file=sys.stdout)


def inventory():
    for f in ("sfincs_map.nc", "sfincs_his.nc"):
        if not (U / f).exists() or not (R / f).exists():
            print(
                f"   {f}: missing in {'upstream' if not (U / f).exists() else 'reference'}"
            )
            continue
        (a, da), (b, db) = inv(R / f), inv(U / f)
        only_r, only_u = sorted(set(a) - set(b)), sorted(set(b) - set(a))
        changed = [
            f"{v}: {a[v]} -> {b[v]}" for v in sorted(set(a) & set(b)) if a[v] != b[v]
        ]
        dch = [
            f"{k}: {da.get(k)} -> {db.get(k)}"
            for k in sorted(set(da) | set(db))
            if da.get(k) != db.get(k)
        ]
        print(f"   {f}: {len(a)} vars (ours) vs {len(b)} (upstream)")
        print(f"     only ours     : {only_r}")
        print(f"     only upstream : {only_u}")
        print(f"     changed       : {changed if changed else 'none'}")
        print(f"     dims changed  : {dch if dch else 'none'}")


def audit():
    from nj_sfincs import premier

    whole, why = premier.output_complete(U)
    print(f"   output_complete: {whole} {why}")


def hydromt_read():
    from hydromt_sfincs import SfincsModel
    from nj_sfincs.validate import core

    m = SfincsModel(root=str(U), mode="r")
    m.read_results()
    keys = sorted(m.output.data) if hasattr(m.output, "data") else sorted(m.results)
    print(f"   read_results keys ({len(keys)}): {keys}")
    for k in ("zs", "zsmax", "hm0", "point_zs", "point_zb", "msk", "zb"):
        print(f"     {k:9s} {'present' if k in keys else 'MISSING'}")
    pz = m.output.data["point_zs"]
    nm = pz["station_name"].values[0]
    nm = nm.decode() if isinstance(nm, bytes) else str(nm)
    t, v = core.his_series(m, nm.strip())
    print(
        f"   his_series('{nm.strip()}'): {len(t)} times, {t[0]} .. {t[-1]}, max {float(max(v)):.3f}"
    )
    print(f"   his_bed: {core.his_bed(m, nm.strip()):.3f}")


def restarts():
    from nj_sfincs import restart

    rst = [p.name for p in U.glob("*.rst")]
    print(f"   rst files: {rst}")
    for p in rst:
        print(f"     {p}: RST_RE {'OK' if restart.RST_RE.match(p) else 'NO MATCH'}")
    for f in ("sfincs_map.nc", "sfincs_his.nc"):
        if (U / f).exists():
            print(
                f"   {f}: last_time_s {restart.last_time_s(U / f)}, readable_until {restart.readable_until(U / f)}"
            )


def log():
    txt = (U / "sfincs.log").read_text(errors="replace")
    pat = re.compile(
        r"(deprecat|unknown|not recogni|alias|obsolete|ignored|Warning)", re.I
    )
    lines = [ln for ln in txt.splitlines() if pat.search(ln)]
    print(f"   {len(lines)} warning-ish lines (first 30):")
    for ln in lines[:30]:
        print("     " + ln.strip())
    calls = re.findall(
        r"(iteration|ended at iteration)\s+(\d+) error =\s+([\d.*]+)\s+%ok =\s+([\d.]+)",
        txt,
    )
    print(f"   SnapWave iteration lines matched by log_calls.py's regex: {len(calls)}")
    if not calls:
        sw = [ln for ln in txt.splitlines() if "iteration" in ln.lower()][:5]
        print("     (none) — sample 'iteration' lines:", sw)
    rev = [ln for ln in txt.splitlines() if "Build-Revision" in ln or "Revision" in ln][
        :2
    ]
    print("   revision lines:", rev)


step("1 inventory (map / his)", inventory)
step("2 premier.output_complete", audit)
step("3 hydromt read_results + validate.core his readers", hydromt_read)
step("4 restart naming + readable_until", restarts)
step("5 sfincs.log", log)
