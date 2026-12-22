"""The rebuilt 2012 products against the test build (products/2012_chart): same code, so expect 0 px to differ."""
import numpy as np
import rasterio

P = "/scratch/tpj8/nj_bight_sfincs_data/bed_rules_nj3r/products"
for n in ("r3_enc", "r3_enc_limit", "pass1", "r4_continuity", "r5_sections", "r7_crossings"):
    with rasterio.open(f"{P}/2012/{n}.tif") as a, rasterio.open(f"{P}/2012_chart/{n}.tif") as b:
        assert a.shape == b.shape and a.transform == b.transform, n
        bad = 0
        for r in range(0, a.height, 2048):
            w = rasterio.windows.Window(0, r, a.width, min(2048, a.height - r))
            x, y = a.read(1, window=w), b.read(1, window=w)
            bad += int((~((x == y) | (np.isnan(x) & np.isnan(y)))).sum())
    print(f"   {n}: {bad} px differ")
