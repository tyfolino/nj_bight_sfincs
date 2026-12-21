"""Stage the nj3r_bed2012b waves-on premier + rain-off twin (idempotent per arm: skip a dir that has a sealed
staged inp with snapwave = 1 and the miche keys). NJ_DOMAIN=nj3r_bed2012b python stage.py [arm ...]"""
import sys
from pathlib import Path

from nj_sfincs.config import BaseConfig, exp_root
import run_experiments as rx

ARMS = sys.argv[1:] or [
    "p4-premier+river-iv+struct-registry2012",
    "p4-premier+rain-off+river-iv+struct-registry2012",
]


def staged(d: Path) -> bool:
    inp = d / "sfincs.inp"
    if not inp.exists() or not (d / "provenance.txt").exists() or (d / "sfincs_map.nc").exists():
        return False
    kv = {ln.split("=")[0].strip(): ln.split("=", 1)[1].strip() for ln in inp.read_text().splitlines() if "=" in ln}
    return kv.get("snapwave") == "1" and kv.get("snapwave_nj_fluxform") == "1" and (d / "sfincs.wvm").exists()


for a in ARMS:
    d = exp_root() / a
    if staged(d):
        print(f"== {a}: staged already — skipped")
        continue
    print("staged", rx.prepare_experiment(a, BaseConfig()), flush=True)
