"""The README's diagnostics (i)-(iii), (v) at 10-29 22:00, 10-30 00:00 and 02:00 (map index 6 / 8 / 10), same definitions as read_cuts.py, without its slow byte compare (T0 is out/T0_compare.txt)."""
import netCDF4 as nc, numpy as np
from concurrent.futures import ProcessPoolExecutor
G = "/scratch/tpj8/engine_gate/breaking_fix_2026-12-18/"
def get(a):
    c, k = a; d = nc.Dataset(G + c + "/sfincs_map.nc"); d.set_auto_mask(False); f = lambda v: d[v][k, :].astype("f8")
    return a, f("hm0"), f("snapwavedepth"), np.hypot(f("fwx"), f("fwy"))
if __name__ == "__main__":
    with ProcessPoolExecutor(9) as ex: R = {a: (h, d, fw) for a, h, d, fw in ex.map(get, [(c, k) for c in ("D0m2", "D1", "D2") for k in (6, 8, 10)])}
    for k in (6, 8, 10):
        h0, d0, _ = R["D0m2", k]; g0 = (abs(h0) < 1e3) & (abs(d0) < 1e3); w0 = g0 & (h0 > .1) & (d0 > .05); clip0 = w0 & (h0 / np.maximum(d0, 1e-3) >= .99 * 2 ** .5 * 2)
        for c in ("D0m2", "D1", "D2"):
            h, d, fw = R[c, k]; g = (abs(h) < 1e3) & (abs(d) < 1e3); w = g & (h > .1) & (d > .05); r = np.where(w, h / np.maximum(d, 1e-3), 0); s = w & (d < 3); fr = (fw / (1024 * .8 * np.maximum(d, 1e-3) ** 1.5 / 15))[clip0 & g]; dv = abs(h - h0)[g0 & g & (d0 > 3)]
            print(f"idx {k:2d} {c:5s} clip {int((r >= .99 * 2 ** .5 * 2).sum()):6d} | p99 hm0/d shallow {np.percentile(r[s], 99):.2f} | fw/fwmax on D0 clip p50 {np.median(fr):.2f} | |dhm0| deep>3 m p50 {np.median(dv):.3f} p99 {np.percentile(dv, 99):.3f} max {dv.max():.2f}")
