"""Where does the headland's own flow reach? In a run whose cape flow is COMPUTED (shift3000 by default), bin the Atlantic nearshore water
(100-700 m off the beach) by distance south of the tip and print the storm-long speed and the level departure from the level forced at the cape."""
import sys, numpy as np, netCDF4
from pyproj import Transformer
n = sys.argv[1] if len(sys.argv) > 1 else "shift3000"; d = np.load(f"c_{n}.npz"); T = Transformer.from_crs(4326, 32618, always_xy=True); tx, ty = T.transform(-75.0898, 38.8025)
x, y, z, mk = d["x"], d["y"], d["z_zmin"], d["mask"]; sp = np.hypot(d["u"], d["v"]); zs = d["zs"]
b = netCDF4.Dataset("/scratch/tpj8/rebuild_nj30_2026-12-22/t2012/sfincs_netbndbzsbzifile.nc"); TM = b["time"][:].filled() / 60; z216 = np.interp(18 + np.arange(zs.shape[0]), TM, b["zs"][:, 216].filled())
# beach x per 100 m of northing: easternmost dry (z > 0.5) cell west of the water
print(n, "band = metres south of the tip (lat 38.8025); water 100-700 m seaward of the beach, bed < -2 m")
print(" south_m  n  bed_med | speed: p50 of hourly band-max, max | U2/2g max (m) | level minus cape level: mean over time, min, max, std in time")
for s in list(range(-500, 3600, 250)):
    row = (np.abs(y - (ty - s)) < 125); land = row & (z > 0.5) & (x < tx + 1500) & (x > tx - 600)
    if not land.any(): continue
    xb = x[land].max(); k = row & (x > xb + 100) & (x < xb + 700) & (z < -2) & (mk > 0)
    if k.sum() < 3: print(s, "no water"); continue
    bm = np.nanmax(sp[:, k], 1); an = np.nanmean(zs[:, k], 1) - z216; an = an[2:]
    print(f"{s:6d} {k.sum():4d} {np.median(z[k]):6.1f} | {np.median(bm):.2f} {bm.max():.2f} | {bm.max() ** 2 / 19.62:.3f} | {an.mean():+.3f} {an.min():+.3f} {an.max():+.3f} {an.std():.3f}")
