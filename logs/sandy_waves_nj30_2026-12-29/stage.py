"""Stage the two waves-on arms and compare them with the waves-off run and with the 12-28 test's staged dir. NJ_DOMAIN=nj30_bed2012, compute node."""
import filecmp, sys
from pathlib import Path
import netCDF4, numpy as np
import run_experiments as rx
from nj_sfincs.config import BaseConfig
R = Path("experiments/nj30_bed2012"); NW = "p4-nowaves+river-iv+struct-registry2012"; T = Path("/scratch/tpj8/engine_gate/wave_engines_2026-12-28/stage/p4-premier+river-iv+struct-registry2012")
A = ["p4-premier+river-iv+struct-registry2012", "p4-premier+rain-off+river-iv+struct-registry2012"]
def inp(p): return {k.strip(): v.strip() for k, v in (l.split("=", 1) for l in open(p / "sfincs.inp") if "=" in l)}
def same(p, q):
    if filecmp.cmp(p, q, shallow=False): return "identical"
    if p.suffix != ".nc": return "DIFFERS"
    x, y = netCDF4.Dataset(p), netCDF4.Dataset(q); return "same values" if all(np.array_equal(np.ma.filled(x[v][:], -9), np.ma.filled(y[v][:], -9)) for v in y.variables if y[v].dtype.kind in "fi") else "DIFFERS"
for a in A:
    if any((R / a / f).exists() for f in ("sfincs_map.nc", "engine.txt", "restart_segments")): sys.exit(f"{a} already holds output: not staged")
    print("staged", rx.prepare_experiment(a, BaseConfig())); D = R / a
    for n, q in (("waves-off run", R / NW), ("12-28 test", T)):
        i, j = inp(D), inp(q); print(f"CHECK {a} vs {n}: inp keys", {k: (i.get(k), j.get(k)) for k in sorted(set(i) | set(j)) if i.get(k) != j.get(k)})
        for f in sorted({p.name for p in D.iterdir() if p.is_file()} | {p.name for p in q.iterdir() if p.is_file()}):
            if f.split(".")[-1] not in ("nc", "obs", "weir", "drn", "crs", "wvm", "bnd", "bhs", "btp", "bwd", "bds") or f in ("sfincs.nc", "sfincs_map.nc", "sfincs_his.nc", "sfincs_subgrid.nc"): continue
            print("CHECK   ", f, same(D / f, q / f) if (D / f).exists() and (q / f).exists() else f"here {(D / f).exists()}, there {(q / f).exists()}")
        x, y = netCDF4.Dataset(D / "sfincs.nc"), netCDF4.Dataset(q / "sfincs.nc")
        for v in ("mask", "z", "snapwave_mask", "scs"):
            if v in x.variables and v in y.variables: s, t = (np.ma.filled(d[v][:].astype(float), -9) for d in (x, y)); s, t = (np.nan_to_num(u, nan=-9) for u in (s, t)); print("CHECK    cells with another", v, int((s != t).sum()), "of", s.size)
        print("CHECK    ground table same file:", (D / "sfincs_subgrid.nc").stat().st_ino == (q / "sfincs_subgrid.nc").resolve().stat().st_ino or filecmp.cmp(D / "sfincs_subgrid.nc", q / "sfincs_subgrid.nc", shallow=False))
