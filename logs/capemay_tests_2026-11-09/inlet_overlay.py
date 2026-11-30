"""Test 3a: the five Cape May County inlets deepened 1 m (2026-11-09), a LOWER-ONLY bed overlay (paint as :min).

Footprint = the C2b analysis footprint (../capemay_backbay_2026-11-09/inlet_bed.py): within 600 m of each inlet axis
(geom.AXES) AND v1.1c flow bed < 0 m NAVD88 (wet). Value = the v1.1c bed there - 1.0 m. The bed is read from
_subgrid_v1_1c/subgrid/dep_subgrid_lev3.tif (1.5625 m, the finest level, which covers the whole area; ROTATED frame,
sampled through the inverse affine, nearest) onto a NORTH-UP 1.5625 m grid in EPSG:32618, one GeoTIFF per inlet +
a VRT. The rebuild regrids it (nearest) onto each level's rotated lattice, so a pixel can pick a neighbour's value:
the realised change is measured after the rebuild (run_capemay.slurm, step A3), not assumed to be exactly -1.0 m.
Writes /scratch/tpj8/nj_bight_sfincs_data/elevation_v4/capemay_tests/ (data/elevation_v4/capemay_tests symlinks to
it) and out/inlet_overlay.csv."""
import subprocess
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import rasterio
from rasterio.transform import from_origin

R = Path("/cache/home/tpj8/nj_bight_sfincs")
D = R / "logs/capemay_tests_2026-11-09"
sys.path.insert(0, str(D))
sys.path.insert(0, str(R / "logs/capemay_backbay_2026-11-09"))
from geom import AXES  # noqa: E402
from inlet_bed import dist_to_polyline  # noqa: E402
from inlet_lines import Sampler  # noqa: E402

LEV3 = R / "experiments/v4_refreeze_swz_v11/_subgrid_v1_1c/subgrid/dep_subgrid_lev3.tif"
OUT = Path("/scratch/tpj8/nj_bight_sfincs_data/elevation_v4/capemay_tests")
RES, BUF, DZ = 1.5625, 600.0, 1.0


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    rows, tifs = [], []
    for name, P in AXES.items():
        P = np.array(P, float)
        x0, y0 = np.floor((P.min(axis=0) - BUF - 50) / RES) * RES
        x1, y1 = np.ceil((P.max(axis=0) + BUF + 50) / RES) * RES
        nx, ny = int(round((x1 - x0) / RES)), int(round((y1 - y0) / RES))
        xc = x0 + (np.arange(nx) + 0.5) * RES
        yc = y1 - (np.arange(ny) + 0.5) * RES
        S = Sampler(LEV3, *P.mean(axis=0), half=max(x1 - x0, y1 - y0) / 2 + 200)
        out = np.full((ny, nx), -9999.0, dtype="float32")
        n_px, dvol, zsum = 0, 0.0, 0.0
        for r0 in range(0, ny, 512):
            r1 = min(ny, r0 + 512)
            GX, GY = np.meshgrid(xc, yc[r0:r1])
            z = S(GX.ravel(), GY.ravel()).reshape(GX.shape)
            near = dist_to_polyline(GX.ravel(), GY.ravel(), P).reshape(GX.shape) <= BUF
            m = near & np.isfinite(z) & (z < 0.0)
            blk = out[r0:r1]
            blk[m] = (z[m] - DZ).astype("float32")
            n_px += int(m.sum())
            zsum += float(z[m].sum())
        tif = OUT / f"inlet_deepen1m_{name}.tif"
        prof = dict(driver="GTiff", dtype="float32", count=1, width=nx, height=ny, crs="EPSG:32618", nodata=-9999.0,
                    transform=from_origin(x0, y1, RES, RES), compress="deflate", tiled=True, blockxsize=256, blockysize=256)
        with rasterio.open(tif, "w", **prof) as dst:
            dst.write(out, 1)
        tifs.append(tif)
        rows.append(dict(inlet=name, px=n_px, area_km2=n_px * RES * RES / 1e6, mean_bed_m=zsum / max(n_px, 1),
                         added_volume_m3=n_px * RES * RES * DZ, file=tif.name))
    vrt = OUT / "inlets_deepen1m_capemay_v4.vrt"
    subprocess.run(["gdalbuildvrt", "-overwrite", str(vrt)] + [t.name for t in tifs], cwd=OUT, check=True)
    df = pd.DataFrame(rows)
    df.to_csv(D / "out/inlet_overlay.csv", index=False, float_format="%.3f")
    print(df.round(3).to_string())
    print("vrt:", vrt)


if __name__ == "__main__":
    main()
