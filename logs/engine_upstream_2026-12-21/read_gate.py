"""Read the upstream-engine gate (2026-12-21). Read-only, one time slice in memory at a time.

    python read_gate.py <gate root> <breaking_fix root>

PEAK cuts (resume from breaking_fix spin's hour-40 restart, hours 40-52 = 10-29 16:00 -> 10-30 04:00), all on the
nj2w 2012 final bed, the 2.1.0 premier inputs with the apex hole closed (sfincs.nc of the 12-14 mask + flux run):
  D0m2  OUR miche-2 engine, the 3.0 lock (flux form, gammax 2)        <breaking_fix root>/D0m2  (reference)
  N2    D0m2 with rhoa 1.25 -> 1.2501 (a NULL: the waves-on noise band)
  U999  UPSTREAM stock (2c4301b), every default (gammax 999, baldock_exponent 2, gammaig 0.7, gamma_fac_br 0.45)
  U2    UPSTREAM stock + snapwave_gammax 2
COLD cuts (hours 0-6 from the template start, tspinup 3600) — the FINDINGS §47 "explodes at hour 1" test:
  spin  OUR miche-2, hours 0-40 (its first 6 map hours)                <breaking_fix root>/spin  (reference)
  S999  UPSTREAM stock
  S2    UPSTREAM stock + gammax 2

Per cut: finite / max |zs|; hourly max hm0 and faces with hm0 > 10 m; on SHALLOW wave faces (depth < 3 m, hm0 > 0.1)
hm0/depth p50 / p99 / max (breaking binds -> p99 ~ sqrt(2)*gamma ~ 1.1; saturated -> grows toward the gammax clip);
zsmax Delta vs the reference over wet faces and in four regional boxes, with N2's Delta as the noise band;
wall time and SnapWave calls (converged / at cap) from the log.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

import netCDF4 as nc
import numpy as np
import pyproj

G, B = Path(sys.argv[1]), Path(sys.argv[2])
PEAK = {"D0m2": B / "D0m2", "N2": G / "N2", "U999": G / "U999", "U2": G / "U2"}
COLD = {"spin": B / "spin", "S999": G / "S999", "S2": G / "S2"}
BOXES = {  # lon0, lon1, lat0, lat1
    "NY bays": (-74.30, -73.75, 40.40, 40.75),
    "back bays (Barnegat-LEH)": (-74.40, -74.00, 39.45, 40.10),
    "Delaware Bay": (-75.60, -74.80, 38.80, 39.50),
    "Atlantic beaches (Cape May-Sandy Hook strip)": (-74.95, -73.95, 38.90, 40.45),
}
SQ2 = np.sqrt(2.0)


def open_(d: Path):
    f = d / "sfincs_map.nc"
    if not f.exists():
        return None
    ds = nc.Dataset(f)
    ds.set_auto_mask(False)
    return ds


def times(ds):
    t = nc.num2date(ds["time"][:], ds["time"].units)
    return [x.strftime("%m-%d %H:%M") for x in t]


def var(ds, k, i=None):
    if k not in ds.variables:
        return None
    v = ds[k]
    # zs / hm0 are (time, face); zsmax is (timemax, face), one block per dtmaxout.
    a = v[i] if (i is not None and v.dimensions[0] in ("time", "timemax")) else v[:]
    a = np.asarray(a, dtype=np.float64).ravel()
    fv = getattr(v, "_FillValue", None)
    if fv is not None:
        a[a == fv] = np.nan
    a[np.abs(a) > 1e6] = np.nan
    return a


def depth(ds, i):
    d = var(ds, "snapwavedepth", i)
    if d is not None:
        return d
    zs, zb = var(ds, "zs", i), var(ds, "zb")
    return None if zs is None or zb is None else zs - zb


def log_info(d: Path):
    out = {}
    g = d / "gate_run.txt"
    if g.exists():
        m = re.search(r"wall_s\s+([\d.]+)", g.read_text())
        out["wall_h"] = float(m.group(1)) / 3600 if m else None
        m = re.search(r"exit\s+(-?\d+)", g.read_text())
        out["exit"] = int(m.group(1)) if m else None
    lg = d / "sfincs.log"
    if lg.exists():
        t = lg.read_text(errors="replace")
        out["conv"] = len(re.findall(r"converged", t, re.I))
        out["cap"] = len(re.findall(r"ended at iteration", t, re.I))
        out["nan_msgs"] = len(re.findall(r"nan|instab|unstable", t, re.I))
        rev = [ln.strip() for ln in t.splitlines() if "Revision" in ln][:1]
        out["rev"] = rev[0] if rev else "?"
    return out


def hourly(name, ds):
    print(
        f"   {name}: hour   max|zs|  max hm0  faces hm0>10  shallow hm0/h p50 / p99 / max  (n shallow wave faces)"
    )
    tt = times(ds)
    fh10 = 0
    for i, t in enumerate(tt):
        zs, hm0 = var(ds, "zs", i), var(ds, "hm0", i)
        if zs is None:
            continue
        mzs = np.nanmax(np.abs(zs))
        nan = int(np.isnan(zs).sum())
        if hm0 is None:
            print(f"     {t}  {mzs:7.2f}  (no hm0)  nan zs {nan}")
            continue
        n10 = int((hm0 > 10).sum())
        fh10 += n10
        h = depth(ds, i)
        msg = ""
        if h is not None:
            sel = (hm0 > 0.1) & (h > 0.05) & (h < 3.0) & np.isfinite(hm0)
            r = hm0[sel] / h[sel]
            if r.size:
                msg = f"{np.median(r):5.2f} / {np.percentile(r, 99):5.2f} / {r.max():7.2f}  ({r.size})"
        print(f"     {t}  {mzs:7.2f}  {np.nanmax(hm0):7.2f}  {n10:9d}   {msg}")
    print(f"     hm0 > 10 m face-hours: {fh10}")
    return fh10


def zsmax_last(ds):
    """The window max = max over every zsmax block (dtmaxout 6 h -> 2 blocks in a 12 h cut)."""
    if "zsmax" not in ds.variables:
        return None
    out = None
    for i in range(ds["zsmax"].shape[0]):
        a = var(ds, "zsmax", i)
        out = a if out is None else np.fmax(out, a)
    return out


def xy_lonlat(ds):
    x = y = None
    for kx, ky in (("mesh2d_face_x", "mesh2d_face_y"), ("x", "y")):
        if kx in ds.variables:
            x, y = np.asarray(ds[kx][:]).ravel(), np.asarray(ds[ky][:]).ravel()
            break
    if x is None and "mesh2d_face_nodes" in ds.variables:
        fn = np.asarray(ds["mesh2d_face_nodes"][:]).astype(np.int64)
        st = int(getattr(ds["mesh2d_face_nodes"], "start_index", 0))
        nx, ny = np.asarray(ds["mesh2d_node_x"][:]), np.asarray(ds["mesh2d_node_y"][:])
        fn = fn - st
        good = fn >= 0
        fn = np.where(good, fn, 0)
        x = (nx[fn] * good).sum(1) / good.sum(1)
        y = (ny[fn] * good).sum(1) / good.sum(1)
    if x is None:
        return None, None
    return pyproj.Transformer.from_crs(32618, 4326, always_xy=True).transform(x, y)


def dstats(d):
    d = d[np.isfinite(d)]
    if not d.size:
        return "n 0"
    a = np.abs(d)
    return (
        f"n {d.size:8d}  mean {d.mean():+.4f}  p50|.| {np.median(a):.4f}  p90 {np.percentile(a, 90):.4f}  "
        f"p99 {np.percentile(a, 99):.4f}  max {a.max():.3f}"
    )


print("== engines / pace / SnapWave calls (from gate_run.txt + sfincs.log)")
for k, d in {**PEAK, **COLD}.items():
    print(f"   {k:5s} {log_info(d)}")

print("\n== PEAK cuts, hourly")
fh = {}
for k, d in PEAK.items():
    ds = open_(d)
    if ds is None:
        print(f"   {k}: no map")
        continue
    fh[k] = hourly(k, ds)
    ds.close()

print(
    "\n== PEAK cuts: zsmax (window max) Delta vs D0m2 on faces wet in both (|zsmax - zb| > 0.05)"
)
ref = open_(PEAK["D0m2"])
if ref is not None:
    zr, zb = zsmax_last(ref), var(ref, "zb")
    lon, lat = xy_lonlat(ref)
    wet_r = np.isfinite(zr) & (zr - np.nan_to_num(zb, nan=-1e9) > 0.05)
    for k in ("N2", "U999", "U2"):
        ds = open_(PEAK[k])
        if ds is None:
            continue
        z = zsmax_last(ds)
        ds.close()
        if z is None or z.size != zr.size:
            print(f"   {k}: zsmax missing or size mismatch")
            continue
        ok = wet_r & np.isfinite(z)
        print(f"   {k:5s} all wet   {dstats((z - zr)[ok])}")
        if lon is not None:
            for bn, (x0, x1, y0, y1) in BOXES.items():
                m = ok & (lon >= x0) & (lon <= x1) & (lat >= y0) & (lat <= y1)
                print(f"         {bn:44s} {dstats((z - zr)[m])}")
    ref.close()

print("\n== COLD cuts (0-6 h), hourly — does it explode?")
for k, d in COLD.items():
    ds = open_(d)
    if ds is None:
        print(f"   {k}: no map")
        continue
    if k == "spin":  # first 6 map hours only
        tt = times(ds)
        print(f"   spin: hours (first 7 of {len(tt)})")
        for i in range(min(7, len(tt))):
            zs, hm0 = var(ds, "zs", i), var(ds, "hm0", i)
            print(
                f"     {tt[i]}  max|zs| {np.nanmax(np.abs(zs)):6.2f}  max hm0 {np.nanmax(hm0) if hm0 is not None else float('nan'):6.2f}"
                f"  hm0>10 {int((hm0 > 10).sum()) if hm0 is not None else -1}"
            )
    else:
        hourly(k, ds)
    ds.close()

print("\n== COLD cuts: zs Delta vs spin at matching map times")
sp = open_(COLD["spin"])
if sp is not None:
    ts = {t: i for i, t in enumerate(times(sp))}
    for k in ("S999", "S2"):
        ds = open_(COLD[k])
        if ds is None:
            continue
        for i, t in enumerate(times(ds)):
            if t in ts:
                a, b = var(ds, "zs", i), var(sp, "zs", ts[t])
                print(f"   {k:4s} {t}  {dstats(a - b)}")
        ds.close()
    sp.close()
