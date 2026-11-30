"""Build deck_fix_v4b: v1.1's deck overlay (deck_fix_v4) with the 11-05 audit's correction (user 11-05:
"fix now, into v1.1"). Same sites, ways, stations and half-widths as logs/decks_2026-11-04/s5_overlay.py
(reconstructed exactly by audit.py -> out/pixels_classified.parquet via analyse.py), but:

  * only DECK pixels are lowered: a pixel standing > 0.3 m above the higher bank measured on the bed AFTER
    the overlay (a neighbouring deck that is itself removed is not a bank); natural water / ground is never
    touched (the RAMP / land->water failure);
  * each deck pixel goes to max(the old ramp value, the bank level on ITS OWN side) — no ramp from a deep side
    into a shallow one;
  * stations where a solid ridge stands beyond the deck on both sides (an embankment crossing the bridge,
    RIDGE) are not painted;
  * unchanged: the 11 CUDEM-fix ways keep their CUDEM values (a survey), and the eye-checked Normandy Rd
    override (osm 513302976: paint +-12 m, flat at the lower side) keeps its built values.
Lower-only like v4 (`deck_fix_v4b:min`, LAST). Writes 1.5 m EPSG:32618 tiles `deck4b_<a>_<b>.tif` + VRT
`deck_fix_v4b.vrt` (relative paths) into data/elevation_v4/deck_fix/ beside deck_fix_v4 (whose files are
not touched), and out/overlay_pixels_v4b.npz.
"""

from __future__ import annotations

import subprocess
from pathlib import Path

import numpy as np
import pandas as pd
import rasterio
from rasterio.transform import from_origin

L = Path(__file__).resolve().parent
O = L / "out"
REPO = Path("/cache/home/tpj8/nj_bight_sfincs")
OUT = REPO / "data/elevation_v4/deck_fix"
RES, ND, BLK = 1.5, -9999.0, 334
KEEP_BUILT = {"513302976"}  # Normandy Rd: eye-checked override, keep as built

P = pd.read_parquet(O / "pixels_classified.parquet")
W = pd.read_csv(O / "ways.csv", dtype={"osm_id": str})
keep_parts = set(W[W.osm_id.isin(KEEP_BUILT)].part)
v = P.new_val.values.copy()
kb = P.part.isin(keep_parts).values
v[kb] = P.val.values[kb]
# lower-only and worth writing: same 0.3 m floor as s5
ok = np.isfinite(v) & (P.z.values - v >= 0.3)
ii = np.floor(P.x.values / RES).astype(np.int64)
jj = np.floor(P.y.values / RES).astype(np.int64)
# a pixel that ANY overlapping way reads as natural bed (or a RIDGE station) is not painted (two ways' strips overlap at divided
# roads and approach toes; the deck reading of one must not override the natural reading of the other) —
# except on the kept CUDEM-fix and Normandy ways
cudw = set(W[W.fix == "cudem"].part)
nat_any = pd.Series((P.natural.values | P.RIDGE.values) & ~P.part.isin(cudw | keep_parts).values).groupby(ii * 10_000_000 + jj).any()
veto = nat_any.reindex(ii * 10_000_000 + jj).values.astype(bool) & ~kb & ~P.part.isin(cudw).values
ok &= ~veto
D = pd.DataFrame(dict(i=ii[ok], j=jj[ok], v=v[ok])).groupby(["i", "j"]).v.min().reset_index()
key = D[["i", "j"]].to_numpy()
val = D.v.to_numpy(np.float32)
print(f"v4b pixels {len(D):,} ({len(D) * RES * RES / 1e6:.3f} km2); v4 had "
      f"{len(np.load(REPO / 'logs/decks_2026-11-04/out/overlay_pixels.npz')['val']):,}")

for f in OUT.glob("deck4b_*.tif"):
    f.unlink()
bi, bj = key[:, 0] // BLK, key[:, 1] // BLK
tiles = []
for a, b in sorted(set(zip(bi.tolist(), bj.tolist()))):
    m = (bi == a) & (bj == b)
    i_, j_ = key[m, 0], key[m, 1]
    ci0, cj1 = i_.min(), j_.max()
    W_, H_ = i_.max() - ci0 + 1, cj1 - j_.min() + 1
    arr = np.full((H_, W_), ND, np.float32)
    arr[cj1 - j_, i_ - ci0] = val[m]
    f = OUT / f"deck4b_{a}_{b}.tif"
    with rasterio.open(f, "w", driver="GTiff", width=W_, height=H_, count=1, dtype="float32", crs="EPSG:32618",
                       transform=from_origin(ci0 * RES, (cj1 + 1) * RES, RES, RES), nodata=ND, compress="deflate",
                       tiled=W_ >= 256 and H_ >= 256) as dst:
        dst.write(arr, 1)
    tiles.append(f.name)
(OUT / "tiles_v4b.txt").write_text("\n".join(tiles) + "\n")
subprocess.run(["gdalbuildvrt", "-overwrite", "-srcnodata", str(ND), "-vrtnodata", str(ND), "-input_file_list",
                "tiles_v4b.txt", "deck_fix_v4b.vrt"], cwd=OUT, check=True)
np.savez_compressed(O / "overlay_pixels_v4b.npz", key=key, val=val)

# self-check: read 3,000 random pixels back through the VRT
rng = np.random.default_rng(0)
s = rng.choice(len(key), min(3000, len(key)), replace=False)
with rasterio.open(OUT / "deck_fix_v4b.vrt") as src:
    got = np.array([x[0] for x in src.sample(zip((key[s, 0] + 0.5) * RES, (key[s, 1] + 0.5) * RES))])
print(f"{len(tiles)} tiles -> {OUT / 'deck_fix_v4b.vrt'}; read-back max |d| = {np.max(np.abs(got - val[s])):.2e}")
