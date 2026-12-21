"""Pair two cuts that differ only in alpha (the CFL factor): pace, gauges, peak water, noise.
usage: python compare_alpha.py <base_dir> <test_dir>   (read-only)"""
import re, sys
from pathlib import Path
import numpy as np, xarray as xr

a, b = Path(sys.argv[1]), Path(sys.argv[2])


def log(d):
    t = (d / "sfincs.log").read_text()
    g = lambda k: float(re.search(k + r"\s*:\s*([\d.]+)", t).group(1))
    return g("Total time"), g(r"Average time step \(s\)")


ta, da = log(a); tb, db = log(b)
print(f"pace: {a.name} {ta:.0f} s (avg dt {da:.3f} s) | {b.name} {tb:.0f} s (avg dt {db:.3f} s) | "
      f"speed-up wall x{ta / tb:.2f}, dt x{db / da:.2f}")
ha, hb = xr.open_dataset(a / "sfincs_his.nc"), xr.open_dataset(b / "sfincs_his.nc")
nm = [x.decode().strip() for x in ha.station_name.values]
za, zb = ha.point_zs.values.astype(float), hb.point_zs.values.astype(float)
d = zb - za
ok = np.isfinite(d).all(axis=0)
rms = np.sqrt(np.nanmean(d ** 2, axis=0)); mx = np.nanmax(np.abs(d), axis=0)
dpk = np.nanmax(zb, axis=0) - np.nanmax(za, axis=0)
J = lambda z: np.nanstd(np.diff(z[::10], 2, axis=0), axis=0)
ja, jb = J(za), J(zb)
print(f"\ngauges ({ok.sum()} always-wet of {len(nm)}): |d peak| median {np.median(np.abs(dpk[ok])):.4f} m, max "
      f"{np.max(np.abs(dpk[ok])):.4f}; RMS d median {np.median(rms[ok]):.4f}, max {np.max(rms[ok]):.4f}; "
      f"10-min jitter median {np.median(ja[ok]):.4f} -> {np.median(jb[ok]):.4f}")
print(f"{'station':32s} {'d_peak':>7s} {'rms_d':>7s} {'max|d|':>7s} {'J_base':>7s} {'J_test':>7s}")
for i in np.argsort(-mx):
    if ok[i] and (mx[i] > 0.02 or ja[i] > 0.05):
        print(f"{nm[i][:32]:32s} {dpk[i]:7.3f} {rms[i]:7.3f} {mx[i]:7.3f} {ja[i]:7.3f} {jb[i]:7.3f}")
ma, mb = xr.open_dataset(a / "sfincs_map.nc"), xr.open_dataset(b / "sfincs_map.nc")
xa = np.nanmax(ma.zsmax.values, axis=0); xb = np.nanmax(mb.zsmax.values, axis=0)
both = np.isfinite(xa) & np.isfinite(xb)
dd = xb[both] - xa[both]; ad = np.abs(dd)
print(f"\npeak water zsmax, {both.sum():,} faces wet in both: |d| p50 {np.percentile(ad, 50):.4f} p90 "
      f"{np.percentile(ad, 90):.4f} p99 {np.percentile(ad, 99):.4f} max {ad.max():.3f} m; mean d {dd.mean():+.4f}; "
      f"> 2 cm {np.sum(ad > 0.02):,}, > 5 cm {np.sum(ad > 0.05):,}, > 10 cm {np.sum(ad > 0.10):,}")
only = np.isfinite(xa) ^ np.isfinite(xb)
print(f"wet in one only: {only.sum():,} faces (base-only {np.sum(np.isfinite(xa) & ~np.isfinite(xb)):,})")
