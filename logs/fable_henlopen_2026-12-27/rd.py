"""Read c_<name>.npz: hourly top speed (depth > 1 m) near the tip (< 1.5 km of -75.0898, 38.8025), near the run's own forced-line shore end, in the 9 km disc, far field;
where the worst is; and the level series at named points. usage: rd.py name [name ...]"""
import sys, numpy as np
from pyproj import Transformer
T = Transformer.from_crs(4326, 32618, always_xy=True); I = Transformer.from_crs(32618, 4326, always_xy=True); tx, ty = T.transform(-75.0898, 38.8025)
for n in sys.argv[1:]:
    d = np.load(f"c_{n}.npz"); x, y, z, mk = d["x"], d["y"], d["z_zmin"], d["mask"]; sp = np.where((d["zs"] - z > 1) & (mk > 0), np.hypot(d["u"], d["v"]), 0)
    tip = np.hypot(x - tx, y - ty) < 1500
    f = np.flatnonzero((mk == 2) & (z < 0.5)); k = f[np.argmin(x[f] + 0 * y[f])] if n.startswith("x2") else f[np.argmin(y[f])]   # shore end = southernmost forced cell
    end = np.hypot(x - x[k], y - y[k]) < 700; h = 18 + np.arange(sp.shape[0])
    print(f"\n{n}: shore end of the forced line at {np.round(I.transform(x[k], y[k]), 4)}, {np.hypot(x[k] - tx, y[k] - ty):.0f} m from the tip; hours {h[0]}-{h[-1]}")
    print("  tip <1.5 km :", np.round(sp[:, tip].max(1), 1).tolist()); print("  end <700 m  :", np.round(sp[:, end].max(1), 1).tolist()); print("  9 km disc   :", np.round(sp.max(1), 1).tolist())
    print("  far field   :", np.round(d["top_far"][:, 1], 1).tolist())
    t = sp.max(1).argmax(); q = sp[t].argmax(); print(f"  worst in disc {sp[t, q]:.1f} m/s at h {h[t]} at {np.round(I.transform(x[q], y[q]), 4)}, bed {z[q]:.1f}, {np.hypot(x[q] - tx, y[q] - ty):.0f} m from tip, {np.hypot(x[q] - x[k], y[q] - y[k]):.0f} m from end; cells > 4 m/s then {(sp[t] > 4).sum()}; cell-hours > 4 m/s {(sp > 4).sum()}; min zs-bnd {np.nanmin(np.where(sp > 0, d['zs'] - np.nanmedian(d['zs'][:, f], 1)[:, None], np.nan)):.2f}")
    tf = d["top_far"]; j = tf[:, 1].argmax(); print(f"  worst far {tf[j, 1]:.1f} at h {18 + j} at {np.round(I.transform(tf[j, 2], tf[j, 3]), 4)} bed {tf[j, 4]:.1f}")
    np.save(f"pt_{n}.npy", d["pt_zs"])
