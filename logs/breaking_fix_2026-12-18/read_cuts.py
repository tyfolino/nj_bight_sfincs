"""Read the breaking-fix cuts against the diagnostics fixed in README.md (before any run).

    python read_cuts.py <gate root> > out/read_cuts.txt

Cuts (all resume from the same hour-40 restart file, run hours 40-52, gammax 2, mask + flux):
  D0m2  miche-2 engine, current 3.0 settings          (the baseline)
  D0m3  miche-3 engine, baldock_opt 1 (default)       (T0: must equal D0m2 BYTE FOR BYTE)
  D1    miche-2 + snapwave_nj_hk_uncapped = 1
  D2    miche-3 + snapwave_nj_hk_uncapped = 1 + snapwave_baldock_opt = 2

Per cut, at every map hour 46-50 and headline at 10-30 00:00:
  (i)   wave faces at the gammax clip (hm0/depth >= 0.99*sqrt(2)*gammax)       want D2 < 10 % of D0m2
  (ii)  p99 of hm0/depth over wave faces with depth < 3 m                      want D2 <= ~1.0
  (iii) |fw|/fwmax on D0m2's clip faces (fwmax = rho*0.8*h^1.5/15)             want D2 <~ 1
  (iv)  SnapWave calls that hit the iteration cap (sfincs.log)                 want D2 <= D0m2
  (v)   |hm0 - hm0(D0m2)| on faces deeper than 3 m in D0m2 (p50 / p99 / max)    want a few cm
Wave face = hm0 > 0.1 m and snapwavedepth > 0.05 m (as logs/gammax_review_2026-12-18/clip_census.py).
One time slice of one file in memory at a time."""
import re
import sys
from pathlib import Path

import netCDF4 as nc
import numpy as np

root = Path(sys.argv[1])
CUTS = ["D0m2", "D0m3", "D1", "D2"]
GX = 2.0
CLIP = 0.99 * np.sqrt(2) * GX
RHO = 1024.0
HEAD = "2012-10-30 00:00"
HOURS = ["2012-10-29 22:00", "2012-10-29 23:00", HEAD, "2012-10-30 01:00", "2012-10-30 02:00"]


def times(d):
    t = nc.num2date(d["time"][:], d["time"].units)
    return [x.strftime("%Y-%m-%d %H:%M") for x in t]


def fields(d, k):
    h = d["hm0"][k, :].astype("f8")
    dep = d["snapwavedepth"][k, :].astype("f8")
    fw = np.hypot(d["fwx"][k, :].astype("f8"), d["fwy"][k, :].astype("f8"))
    good = (np.abs(h) < 1e3) & (np.abs(dep) < 1e3)
    wave = good & (h > 0.1) & (dep > 0.05)
    r = np.where(wave, h / np.maximum(dep, 1e-3), 0.0)
    return h, dep, fw, good, wave, r


def capped(log):
    s = Path(log).read_text(errors="replace")
    return len(re.findall(r"ended at iteration", s)), len(re.findall(r"converged at iteration", s))


# ── T0: D0m3 must equal D0m2 byte for byte (every variable of map + his, all records) ──
print("== T0: D0m3 (miche-3, baldock_opt 1) vs D0m2 (miche-2), byte for byte")
t0_ok = True
for fn in ("sfincs_map.nc", "sfincs_his.nc"):
    a, b = nc.Dataset(root / "D0m2" / fn), nc.Dataset(root / "D0m3" / fn)
    for a_ in (a, b):
        a_.set_auto_mask(False)
    bad = []
    for v in a.variables:
        if v in ("total_runtime", "average_dt") or v not in b.variables:
            continue
        va, vb = a[v], b[v]
        if va.shape != vb.shape:
            bad.append(f"{v} shape {va.shape} vs {vb.shape}")
            continue
        if va.ndim >= 1 and va.shape[0] > 1 and va.ndim > 1:
            same = all(
                np.array_equal(np.asarray(va[i]).view(np.uint8), np.asarray(vb[i]).view(np.uint8))
                for i in range(va.shape[0])
            )
        else:
            same = np.array_equal(np.atleast_1d(np.asarray(va[:])).view(np.uint8), np.atleast_1d(np.asarray(vb[:])).view(np.uint8))
        if not same:
            bad.append(v)
    print(f"   {fn}: {len(a.variables)} variables, differing: {bad or 'none'}")
    t0_ok &= not bad
print(f"   T0 {'PASS: bit-identical' if t0_ok else 'FAIL: stop, D2 is not interpretable'}")

# ── the diagnostics ──
ref = nc.Dataset(root / "D0m2" / "sfincs_map.nc")
ref.set_auto_mask(False)
tref = times(ref)
ref_slices = {}
for hh in HOURS:
    if hh in tref:
        h, dep, fw, good, wave, r = fields(ref, tref.index(hh))
        ref_slices[hh] = (h, wave & (r >= CLIP), good & (dep > 3.0))
print("\n== per cut (gammax 2)")
print("cut    hour              (i) at clip  (ii) p99 h/d (h<3m) (iii) fw/fwmax on D0 clip faces p50/p90   (v) |dhm0| h>3m p50/p99/max")
for c in CUTS:
    p = root / c / "sfincs_map.nc"
    if not p.exists():
        print(f"{c:6s} (no map)")
        continue
    d = nc.Dataset(p)
    d.set_auto_mask(False)
    tt = times(d)
    for hh in HOURS:
        if hh not in tt or hh not in ref_slices:
            continue
        h, dep, fw, good, wave, r = fields(d, tt.index(hh))
        h0, clip0, deep0 = ref_slices[hh]
        at = wave & (r >= CLIP)
        shallow = wave & (dep < 3.0)
        p99 = np.percentile(r[shallow], 99) if shallow.any() else np.nan
        fwmax = RHO * 0.8 * np.maximum(dep, 1e-3) ** 1.5 / 15.0
        fr = (fw / fwmax)[clip0 & good]
        dv = np.abs(h - h0)[deep0 & good]
        mark = " <-" if hh == HEAD else ""
        print(
            f"{c:6s} {hh}  {at.sum():9d}   {p99:10.3f}          "
            f"{np.percentile(fr, 50):8.3f} {np.percentile(fr, 90):8.3f}                 "
            f"{np.percentile(dv, 50):.3f} {np.percentile(dv, 99):.3f} {dv.max():.3f}{mark}"
        )
    d.close()

print("\n== (iv) SnapWave calls: capped / converged (sfincs.log)")
for c in CUTS:
    log = root / c / "sfincs.log"
    if log.exists():
        n_cap, n_conv = capped(log)
        print(f"   {c:6s} capped {n_cap:3d}  converged {n_conv:3d}")
