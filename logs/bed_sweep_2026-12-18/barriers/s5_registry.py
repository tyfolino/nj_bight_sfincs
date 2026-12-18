"""S3a (c): every line of the dated weir sets vs its own bed's pixel crest and (NLD-based lines) the NLD crest.

    python -I s5_registry.py     (compute node; ~3 min, < 8 G)

Per line, every 5 m: weir crest (linear between vertices), pixel crest = max of the bed raster over a +-12 m
normal transect at 3 m (affine), NLD crest = the nearest NLD route vertex within 15 m (US ft -> m).
Flag runs of >= 15 m where weir < pixel - 0.30 AND weir < NLD - 0.30 (or no NLD): the model line is lower than both
the bed's own barrier and the survey. Lines drawn AT ground by design (ties, gates-open variants, the Bayway wall) are
reported, not flagged. Writes out/registry_<set>.csv (one row per line) and out/registry_runs_<set>.csv.
"""

import sys

sys.path.insert(
    0, "/cache/home/tpj8/nj_bight_sfincs/logs/bed_sweep_2026-12-18/barriers"
)
import geopandas as gpd
import numpy as np
import pandas as pd
from blib import NLD, OUT, RASTER, TO_LL, TO_UTM, USFT, WEIRSET, Pixels, log, read_weir
from scipy.spatial import cKDTree
from shapely.geometry import LineString

routes = gpd.read_file(NLD / "layer_15.geojson")
P, Z = [], []
for g in routes.geometry:
    for part in [g] if g.geom_type == "LineString" else list(g.geoms):
        c = np.asarray(part.coords)
        if c.shape[1] < 3:
            continue
        xx, yy = TO_UTM.transform(c[:, 0], c[:, 1])
        ls = LineString(np.c_[xx, yy, c[:, 2]])
        s = np.arange(0, ls.length, 3.0)
        q = np.array([ls.interpolate(v).coords[0] for v in s])
        P.append(q[:, :2])
        Z.append(np.where(q[:, 2] > 0.5, q[:, 2] * USFT, np.nan))
nld_tree = cKDTree(np.vstack(P))
nld_z = np.concatenate(Z)
BYDESIGN = ("tie", "ground", "bayway", "guard")

for key, (b, wf) in WEIRSET.items():
    px = Pixels(RASTER[b])
    rows, runs = [], []
    for name, r in read_weir(wf):
        ls = LineString(r[:, :3])
        s = np.arange(0, ls.length, 5.0)
        q = np.array([ls.interpolate(v).coords[0] for v in s])
        if len(q) < 2:
            continue
        t = np.gradient(q[:, :2], axis=0)
        t /= np.maximum(np.hypot(t[:, 0], t[:, 1]), 1e-9)[:, None]
        nrm = np.c_[-t[:, 1], t[:, 0]]
        off = np.arange(-12, 12.1, 3.0)
        X = q[:, 0, None] + nrm[:, 0, None] * off
        Y = q[:, 1, None] + nrm[:, 1, None] * off
        pc = px.sample(X, Y).reshape(X.shape)
        pcrest = np.nanmax(np.where(np.isfinite(pc), pc, -99), axis=1)
        pcrest[pcrest < -98] = np.nan
        d, j = nld_tree.query(q[:, :2])
        zn = np.where(d <= 15, nld_z[j], np.nan)
        wz = q[:, 2]
        low = (wz < pcrest - 0.30) & ((wz < zn - 0.30) | ~np.isfinite(zn))
        design = any(k in name.lower() for k in BYDESIGN)
        # runs of >= 3 consecutive samples
        run_m = 0.0
        i = 0
        while i < len(low):
            if low[i]:
                k = i
                while k < len(low) and low[k]:
                    k += 1
                if k - i >= 3:
                    lon, lat = TO_LL.transform(q[(i + k) // 2, 0], q[(i + k) // 2, 1])
                    runs.append(
                        dict(
                            set=key,
                            line=name,
                            by_design=design,
                            start_m=s[i],
                            len_m=5.0 * (k - i),
                            lon=lon,
                            lat=lat,
                            weir_p50=float(np.median(wz[i:k])),
                            pixel_p50=float(np.nanmedian(pcrest[i:k])),
                            nld_p50=float(np.nanmedian(zn[i:k]))
                            if np.isfinite(zn[i:k]).any()
                            else np.nan,
                        )
                    )
                    run_m += 5.0 * (k - i)
                i = k
            else:
                i += 1
        lon, lat = TO_LL.transform(q[len(q) // 2, 0], q[len(q) // 2, 1])
        rows.append(
            dict(
                set=key,
                line=name,
                by_design=design,
                length_m=ls.length,
                lon=lon,
                lat=lat,
                weir_p50=float(np.median(wz)),
                pixel_p50=float(np.nanmedian(pcrest)),
                weir_minus_pixel_p50=float(np.nanmedian(wz - pcrest)),
                nld_share=float(np.isfinite(zn).mean()),
                weir_minus_nld_p50=float(np.nanmedian(wz - zn))
                if np.isfinite(zn).any()
                else np.nan,
                low_run_m=run_m,
            )
        )
    pd.DataFrame(rows).to_csv(
        OUT / f"registry_{key}.csv", index=False, float_format="%.3f"
    )
    pd.DataFrame(runs).to_csv(
        OUT / f"registry_runs_{key}.csv", index=False, float_format="%.3f"
    )
    log(
        f"{key}: {len(rows)} lines, {len(runs)} low runs ({sum(r['len_m'] for r in runs):.0f} m), "
        f"{sum(r['len_m'] for r in runs if not r['by_design']):.0f} m not by design"
    )
