"""Which faces would a steepness ceiling touch, in the saved `asis` cut (3.0 mesh, 12-22)? Ceiling on Hrms = 0.88/k * tanh(gammax*k*h/0.88), gammax = 2:
the solver's own Miche form with the present ceiling's gammax in place of gamma, so it tends to today's gammax*h in shallow water and to 0.88/k in deep water."""
import netCDF4 as nc, numpy as np, pyproj
from concurrent.futures import ProcessPoolExecutor
G = "/scratch/tpj8/engine_gate/wave_test_2026-12-22/asis/sfincs_map.nc"
def geo():
    d = nc.Dataset(G); d.set_auto_mask(False); n = d["mesh2d_face_nodes"][:, 0] - 1; n2 = d["mesh2d_face_nodes"][:, 2] - 1
    X, Y = d["mesh2d_node_x"][:], d["mesh2d_node_y"][:]; lo, la = pyproj.Transformer.from_crs(32618, 4326, always_xy=True).transform((X[n] + X[n2]) / 2, (Y[n] + Y[n2]) / 2)
    return lo, la
def one(i):
    d = nc.Dataset(G); d.set_auto_mask(False); f = lambda v: d[v][i, :].astype("f8"); h, t, dep = f("hm0"), f("tp"), f("snapwavedepth")
    g = (abs(h) < 1e3) & (abs(dep) < 1e3) & (t > .5) & (t < 60) & (dep > .1) & (h > .05); s = 2 * np.pi / np.where(g, t, 10); dd = np.where(g, dep, 1)
    k = s**2 / 9.81
    a = s**2 * dd / 9.81; kh = a / np.sqrt(np.tanh(np.minimum(a, 50)))          # Eckart start, then Newton on a = kh tanh kh
    for _ in range(6): th = np.tanh(kh); kh = kh - (kh * th - a) / (th + kh * (1 - th**2))
    k = kh / dd; cap = np.sqrt(2) * .88 / k * np.tanh(2 * kh / .88); old = np.sqrt(2) * 2 * dd
    return i, h, t, dd, g, cap, old
if __name__ == "__main__":
    lo, la = geo(); dela = (lo > -75.6) & (lo < -74.85) & (la > 38.7) & (la < 39.5)
    print("hour | faces over the new ceiling: all, > 3 m deep, Delaware mouth | faces hm0 > 11 m: before -> after | at faces > 11 m: median Tp, new ceiling (m) | outside Delaware, > 10 m deep: faces hit, median cut (m)")
    with ProcessPoolExecutor(8) as ex:
        for i, h, t, dd, g, cap, old in ex.map(one, range(19)):
            hit = g & (h > cap * 1.001); big = g & (h > 11); aft = np.minimum(h, cap); far = hit & ~dela & (dd > 10)
            m = lambda a, w: float(np.median(a[w])) if w.any() else float("nan")
            print(f"{36+i} | {hit.sum():6d} {(hit & (dd > 3)).sum():6d} {(hit & dela).sum():6d} | {big.sum():5d} -> {(g & (aft > 11)).sum():5d} | {m(t, big):5.1f} s {m(cap, big):5.1f} | {far.sum():5d} {m(h - cap, far):.2f}", flush=True)
