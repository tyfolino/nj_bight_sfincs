"""Every hm0 > 11 m event in the Delaware mouth, in each kept run: how high, what period, what the steepness ceiling allows, wind / depth / force there."""
import netCDF4 as nc, numpy as np, pyproj
from concurrent.futures import ProcessPoolExecutor
E = "/cache/home/tpj8/nj_bight_sfincs/experiments/"
R = {"3.0 premier": E + "nj3r_bed2012b/p4-premier+river-iv+struct-registry2012", "3.0 rain-off": E + "nj3r_bed2012b/p4-premier+rain-off+river-iv+struct-registry2012",
     "asis": "/scratch/tpj8/engine_gate/wave_test_2026-12-22/asis", "2.1.0": E + "nj2w_bed2012_final/p4-premier+river-iv+struct-cohansey-checkvalve+weir-dikes-levees+weir-seabright"}
def one(a):
    name, h = a; d = nc.Dataset(R[name] + "/sfincs_map.nc"); d.set_auto_mask(False); tt = d["time"][:].astype("f8"); u = d["time"].units
    t0 = (np.datetime64(u.split("since ")[1].strip().replace(" ", "T")[:19]) - np.datetime64("2012-10-28T00:00:00")) / np.timedelta64(1, "s"); hr = (tt + t0) / 3600; i = int(np.argmin(abs(hr - h)))
    if abs(hr[i] - h) > .02: return f"{name} h{h}: no output"
    f = lambda v: d[v][i, :].astype("f8"); hm = f("hm0"); hm = np.where(abs(hm) < 1e3, hm, 0); w = np.where(hm > 11)[0]
    if not len(w): return f"{name:13s} h{h} | none (max {hm.max():.1f})"
    t, dep = f("tp")[w], f("snapwavedepth")[w]; hh = hm[w]; fw = np.hypot(f("fwx"), f("fwy"))[w]; s = 2 * np.pi / np.maximum(t, .5); a = s**2 * dep / 9.81; kh = a / np.sqrt(np.tanh(np.minimum(a, 50)))
    for _ in range(6): th = np.tanh(kh); kh = kh - (kh * th - a) / (th + kh * (1 - th**2))
    cap = np.sqrt(2) * .88 / (kh / dep) * np.tanh(2 * kh / .88); q = lambda v: "/".join(f"{x:.1f}" for x in np.percentile(v, [10, 50, 90])); aft = np.minimum(hh, cap)
    return f"{name:13s} h{h} | faces {len(w):5d} | hm0 p10/50/90 {q(hh)} max {hh.max():.1f} | Tp {q(t)} | depth {q(dep)} | ceiling {q(cap)} | still > 11 m after: {(aft > 11).sum():5d}, max {aft.max():.1f} | force p50 {np.median(fw):.2g} max {fw.max():.2g}"
if __name__ == "__main__":
    J = [("3.0 premier", h) for h in (46, 47, 48, 71)] + [("3.0 rain-off", h) for h in (47, 71)] + [("asis", 48)] + [("2.1.0", h) for h in (49, 50)]
    with ProcessPoolExecutor(9) as ex:
        for l in ex.map(one, J): print(l, flush=True)
