"""The power map's water layer for Model 2.0.1 (AGU poster, 2026-11-30).

    NJ_DOMAIN=<nj2w_bed2012|nj2w_bed2026> python reports/agu_2026-12/maps/run_wet15.py <arm>   (via srun, ~10 G)

Runs ``reports/poster_2026-11-13/fig3_wet_layer.build`` UNCHANGED (the 11-13 poster's Fig 3 layer: peak depth >= 0.15 m
above the pixel ground on the run's NATIVE 3.125 m floodmap, at the FEMA MOTF 15 m cell centres, land = bed > 0 m,
inside the run's own active faces), writing into this directory instead of /scratch/tpj8/poster_2026-11-13/fig3.
"""

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "reports/poster_2026-11-13")]

import fig3_wet_layer as w  # noqa: E402

from nj_sfincs import domain  # noqa: E402

w.CACHE = HERE  # build() reads the module global
if __name__ == "__main__":
    w.build(domain.active().name, sys.argv[1])
