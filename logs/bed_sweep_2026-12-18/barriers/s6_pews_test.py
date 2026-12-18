"""Is the Keansburg leveed-area leak (storm sets) the Pews stop-log opening (user 12-14: open in every set)?

    python -I s6_pews_test.py    (compute node; ~3 min)

Swap `pews_levee_gapclosed` open -> its superseded shut variant in C1 / C2, re-walk, and report the normally-dry
area that switches at the Sandy level, plus the same with the Keansburg NLD route crossings raised to the NLD crest
on top (anything left = a gap other than the stop logs).
"""

import sys

sys.path.insert(
    0, "/cache/home/tpj8/nj_bight_sfincs/logs/bed_sweep_2026-12-18/barriers"
)
import numpy as np
import pandas as pd
from blib import OUT, REG, WEIRSET, Graph, Mesh, log, read_weir

F = dict(np.load(OUT / "faces.npz", allow_pickle=False))
area, Lf = F["area"].astype("f8"), F["L_sandy"].astype("f8")
lon, lat = F["lon"], F["lat"]
box = (lon > -74.16) & (lon < -74.09) & (lat > 40.42) & (lat < 40.46)
shut = read_weir(REG / "geometry/pews_levee_gapclosed__shut.weir")
for key in ("2012_storm", "2026_storm"):
    b, wf = WEIRSET[key]
    m = Mesh(b)
    g = Graph(m)
    nd = np.load(OUT / f"bed_{b}.npz")["nd"]
    lines = [(n, r) for n, r in read_weir(wf) if n != "pews_levee_gapclosed"] + shut
    tmp = OUT / f"_pews_shut_{key}.weir"
    with open(tmp, "w") as f:
        for n, r in lines:
            f.write(f"{n}\n{len(r)} {r.shape[1]}\n")
            for row in r:
                f.write(" ".join(f"{v:.4f}" for v in row) + "\n")
    cz = np.load(OUT / f"conn_{key}.npz")
    C0 = cz["C"].astype("f8")
    kept, _ = m.engine_weirs(tmp)
    C1, _ = g.connect(m.sill(kept))
    sw = nd & np.isfinite(C1) & (C0 <= Lf) & (C1 > Lf)
    X = pd.read_csv(OUT / f"nld_crossings_{key}.csv")
    X = X[X.system.str.startswith("Raritan Bay")]
    w2 = m.sill(kept)
    w2[X.uv.to_numpy()] = np.maximum(w2[X.uv.to_numpy()], X.nld_m.to_numpy())
    C2, _ = g.connect(w2)
    sw2 = nd & np.isfinite(C2) & (C1 <= Lf) & (C2 > Lf)
    log(
        f"{key}: u/v {len(kept)}; stop logs SHUT -> {area[sw].sum() / 1e6:.3f} km2 normally-dry switch dry at Sandy "
        f"({area[sw & box].sum() / 1e6:.3f} in the Keansburg box); then NLD route raised -> a further "
        f"{area[sw2].sum() / 1e6:.3f} km2 ({area[sw2 & box].sum() / 1e6:.3f} in the box)"
    )
    still = nd & box & np.isfinite(C2) & (C2 <= Lf)
    log(
        f"   Keansburg box normally-dry still connected below Sandy with both: {area[still].sum() / 1e6:.3f} km2"
    )
    tmp.unlink()
