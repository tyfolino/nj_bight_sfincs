"""The rebuild's acceptance table (limits fixed 2026-12-22, before the build). Exit 1 if a hard check fails. Read-only."""
import re
import sys
from pathlib import Path

import netCDF4
import numpy as np

import nj_sfincs  # noqa: F401
from nj_sfincs import premier

H = Path(__file__).resolve().parent
S = Path("/scratch/tpj8/rebuild_nj30_2026-12-22")
RUN = Path(sys.argv[1]) if len(sys.argv) > 1 else S / "t2012"
BASE = Path("/scratch/tpj8/engine_gate/mesh_buffer_2026-12-22/base")
rows = []


def add(what, got, limit, ok):
    rows.append((what, got, limit, {True: "ok", False: "🔴 FAIL", None: "⚠️ look"}[ok]))


def noisy(d):
    """Area share [%] of water wet all of hours 3-6 whose 10-min 2nd difference has std > 0.05 m."""
    with netCDF4.Dataset(d / "sfincs.nc") as g, netCDF4.Dataset(d / "sfincs_subgrid.nc") as s, netCDF4.Dataset(d / "sfincs_map.nc") as m:
        a = (float(g.getncattr("dx")) / 2.0 ** (g["level"][:].filled(1) - 1)) ** 2 / 1e6
        act, zmin = g["mask"][:].filled(0) > 0, s["z_zmin"][:].filled(np.nan)
        t = (m["time"][:] - m["time"][0]) / 3600.0
        k = np.flatnonzero((t >= 3 - 1e-6) & (t <= 6 + 1e-6))[:: max(1, round((1 / 6) / (t[1] - t[0])))]
        z = np.stack([np.ma.filled(m["zs"][int(i)], np.nan) for i in k])
    assert len(k) > 10, (d, len(k))
    wet = act & np.isfinite(z).all(axis=0) & (np.where(np.isfinite(z), z, np.inf).min(axis=0) > zmin + 0.05)
    J = np.diff(z[:, wet], 2, axis=0).std(axis=0)
    return 100 * a[wet][J > 0.05].sum() / a[wet].sum(), a[wet].sum(), wet.sum()


def dt(d):
    return float(re.search(r"Average time step \(s\)\s*:\s*([\d.]+)", (d / "sfincs.log").read_text(errors="replace")).group(1))


if RUN == S / "t2012":
    fa, fb = (premier.domain_fingerprint(S / p) for p in ("frozen_mesh_nj30_candidate", "audit/nj3r_build"))
    add("two mesh builds agree", str(fa), str(fb), fa == fb)
    # the script's own verdict line, not the "[mask] ... invariants below ..." message before it (false FAIL, 12-24)
    inv = re.search(r"^mask in .*; invariants (.*)$", (H / "mesh_audit.log").read_text(), re.M).group(1)
    add("mesh invariants", inv, "PASS", inv.strip() == "PASS")
with netCDF4.Dataset(RUN / "sfincs.nc") as g:
    n, act = g["mask"].size, int((g["mask"][:] > 0).sum())
add("cells", f"{n:,} ({act:,} computed)", "about 7,700,000", True if n <= 7.75e6 else None)
a, b = dt(RUN), dt(BASE)
add("average time step [s]", f"{a:.3f}", f">= {b:.3f} (nj3r)", True if a >= 0.98 * b else None)
(p, km, nw), (p0, km0, _) = noisy(RUN), noisy(BASE)
add("noisy water, hours 3-6 [% of area]", f"{p:.3f} of {km:,.0f} km2", f"<= 0.2 (nj3r {p0:.3f} of {km0:,.0f})", bool(p <= 0.2))
m = re.search(r"(\d+) structure u/v points found", (RUN / "sfincs.log").read_text(errors="replace"))
w = re.search(r"ENGINE (\d+)", (H / "weir.txt").read_text()) if (H / "weir.txt").exists() else None
add("levee links, 2012 bed", m and m.group(1), f"predicted {w and w.group(1)}", bool(m and w and m.group(1) == w.group(1)))
st = (H / "stage.log").read_text() if (H / "stage.log").exists() else ""
warn = [t.strip() for t in st.splitlines() if "⚠️" in t]
add("gauges and drains on computed cells", f"{len(warn)} off", "0", None if warn or not st else True)
w = [max(len(str(r[i])) for r in rows) for i in range(4)]
for r in rows:
    print("  ".join(str(v).ljust(w[i]) for i, v in enumerate(r)))
print("\n".join(warn))
print("Not covered here: levee links on the 2026 bed (no 2026 structure file on this mesh yet), the tide, the storm.")
sys.exit(any("FAIL" in r[3] for r in rows))
