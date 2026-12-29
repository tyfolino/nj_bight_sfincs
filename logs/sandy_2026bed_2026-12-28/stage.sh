# Soil values of the 2026 template, then the staged run. srun -c 8 --mem=100G
set -euo pipefail; cd /cache/home/tpj8/nj_bight_sfincs; export PATH=$HOME/nj_sandy_sfincs/micromamba/envs/sfincs/bin:$PATH PYTHONPATH=$PWD NJ_ROOT=$PWD NJ_DOMAIN=nj30_bed2026 HDF5_USE_FILE_LOCKING=FALSE; H=logs/sandy_2026bed_2026-12-28; T=experiments/nj30_bed2026/_template_sealed
[ -f $T/cn_rewrite.json ] || python -W ignore -u scripts/set_template_cn.py $T --check-from cn_v4 --cn cn_2025_v4 --apply > $H/cn.log 2>&1 || { tail -20 $H/cn.log; exit 4; }
tail -2 $H/cn.log; python -m nj_sfincs.premier $T 2>&1 | tail -2
python -W ignore -u - > $H/stage.log 2>&1 <<'PY' || { tail -40 $H/stage.log; exit 5; }
from nj_sfincs.config import BaseConfig
import run_experiments as rx
print("staged", rx.prepare_experiment("p4-nowaves+river-iv+struct-registry2026", BaseConfig()))
PY
grep -E "\[bnd\]|sources|moved|staged" $H/stage.log | cut -c1-220
python -W ignore - <<'PY'
import netCDF4, numpy as np, os, filecmp
A, B = "experiments/nj30_bed2026/p4-nowaves+river-iv+struct-registry2026", "experiments/nj30_bed2012/p4-nowaves+river-iv+struct-registry2012"
i = [dict(l.split("=", 1) for l in open(d + "/sfincs.inp") if "=" in l) for d in (A, B)]; i = [{k.strip(): v.strip() for k, v in x.items()} for x in i]
print("sfincs.inp keys that differ:", {k: (i[0].get(k), i[1].get(k)) for k in sorted(set(i[0]) | set(i[1])) if i[0].get(k) != i[1].get(k)})
for f in ("sfincs_netbndbzsbzifile.nc", "sfincs_netamuv.nc", "sfincs_netamp.nc", "sfincs_netampr.nc", "sfincs_netsrcdisfile.nc", "sfincs.obs", "sfincs.weir", "sfincs.drn"):
    p, q = f"{A}/{f}", f"{B}/{f}"
    if not (os.path.exists(p) and os.path.exists(q)): print("  ", f, "exists:", os.path.exists(p), os.path.exists(q)); continue
    if filecmp.cmp(p, q, shallow=False): print("  ", f, "identical"); continue
    if f.endswith(".nc"):
        x, y = netCDF4.Dataset(p), netCDF4.Dataset(q); print("  ", f, "same values:", all(np.array_equal(np.ma.filled(x[v][:], -9), np.ma.filled(y[v][:], -9)) for v in y.variables if y[v].dtype.kind in "fi"))
    else: print("  ", f, "DIFFERS")
for v, f in (("scs", "sfincs.nc"), ("mask", "sfincs.nc"), ("z", "sfincs.nc")):
    x, y = (np.asarray(netCDF4.Dataset(f"{d}/{f}")[v][:]) for d in (A, B)); print("  cells with another", v, int((~((x == y) | (np.isnan(x.astype(float)) & np.isnan(y.astype(float))))).sum()))
PY
grep -E "rstout|dtmaxout|weirfile|drnfile|infil|scsfile|cnb" experiments/nj30_bed2026/p4-nowaves+river-iv+struct-registry2026/sfincs.inp; ls -lL experiments/nj30_bed2026/p4-nowaves+river-iv+struct-registry2026/sfincs_subgrid.nc experiments/nj30/_subgrid_nj30_2026/sfincs_subgrid.nc | awk '{print $5,$9}'
