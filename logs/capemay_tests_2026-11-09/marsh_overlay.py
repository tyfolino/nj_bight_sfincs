"""Test 3b: tidal-marsh Manning n x 1/2 in the Cape May County Atlantic back bays (2026-11-09).

Overlay value 0.0225 (= 0.5 x 0.045, NLCD 95 'Emergent Herbaceous Wetlands' in data/roughness/NLCD_CONUS_mapping.csv)
on every NLCD 2012 class-95 pixel inside the back-bay polygon (marsh_polygon_capemay.csv, 10 named vertices; its
west edge follows the US 9 / Garden State Parkway spine so the Delaware Bay marshes stay out), NaN elsewhere. On
nlcd_2012_v4's own grid and CRS (30 m Albers), as manning_developed_v4. Painted AFTER manning_developed_v4 and
BEFORE manning_water_v4 / manning_channel_v4e, so the lake and channel n still win where they did, and the result
is exactly 'marsh n halved' (developed and marsh pixels never overlap: different classes).
NWI E2EM (estuarine intertidal emergent) is not on disk (only E1/R1/ponds under scratch audit/impoundment/), so
NLCD 95 stands in for tidal marsh; inside this polygon NLCD 95 is the salt marsh between the barrier islands and
the mainland. Writes data/roughness_v4/manning_marsh_half_capemay_v4.tif, out/marsh_overlay.json,
fig/marsh_overlay.png."""
import json
from pathlib import Path

import matplotlib
import numpy as np
import pandas as pd
import rasterio
from pyproj import Transformer
from rasterio.features import geometry_mask
from rasterio.windows import from_bounds
from shapely.geometry import Polygon, mapping
from shapely.ops import transform as stransform

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

R = Path("/cache/home/tpj8/nj_bight_sfincs")
D = R / "logs/capemay_tests_2026-11-09"
NLCD = R / "data/roughness_v4/nlcd_2012_v4.tif"
OUT = R / "data/roughness_v4/manning_marsh_half_capemay_v4.tif"
N95, FACTOR = 0.045, 0.5


def main():
    V = pd.read_csv(D / "marsh_polygon_capemay.csv")
    poly_ll = Polygon(zip(V.lon, V.lat))
    with rasterio.open(NLCD) as src:
        tr = Transformer.from_crs(4326, src.crs, always_xy=True)
        poly = stransform(lambda x, y, z=None: tr.transform(x, y), poly_ll)
        win = from_bounds(*poly.bounds, transform=src.transform).round_offsets().round_lengths()
        lc = src.read(1, window=win)
        wtr = src.window_transform(win)
        inside = ~geometry_mask([mapping(poly)], out_shape=lc.shape, transform=wtr)
        marsh = inside & (lc == 95)
        prof = src.profile.copy()
        prof.update(dtype="float32", nodata=np.nan, compress="deflate", tiled=True, blockxsize=512, blockysize=512,
                    width=lc.shape[1], height=lc.shape[0], transform=wtr, count=1)
        out = np.where(marsh, np.float32(N95 * FACTOR), np.float32(np.nan)).astype("float32")
        with rasterio.open(OUT, "w", **prof) as dst:
            dst.write(out, 1)
        px = abs(src.transform.a * src.transform.e)
    cls, cnt = np.unique(lc[inside], return_counts=True)
    info = dict(file=str(OUT), value=float(N95 * FACTOR), marsh_px=int(marsh.sum()), marsh_km2=float(marsh.sum() * px / 1e6),
                polygon_km2=float(inside.sum() * px / 1e6),
                classes_inside_km2={int(c): round(float(n * px / 1e6), 2) for c, n in zip(cls, cnt)})
    (D / "out/marsh_overlay.json").write_text(json.dumps(info, indent=1) + "\n")
    print(json.dumps(info, indent=1))
    fig, ax = plt.subplots(figsize=(8, 9))
    show = np.where(lc == 95, 2, np.where((lc == 11) | (lc == 0) | (lc == 250), 0, 1)).astype(float)
    show[marsh] = 3
    ext = [wtr.c, wtr.c + wtr.a * lc.shape[1], wtr.f + wtr.e * lc.shape[0], wtr.f]
    ax.imshow(show, extent=ext, cmap=matplotlib.colors.ListedColormap(["#cfe3f3", "#e8e2d4", "#b9a35a", "#2b8a3e"]),
              vmin=-0.5, vmax=3.5, interpolation="nearest")
    ax.plot(*poly.exterior.xy, "k-", lw=0.8)
    for (x, y), nm in zip(zip(*poly.exterior.xy), list(V.name) + [V.name.iloc[0]]):
        ax.annotate(nm, (x, y), fontsize=6)
    ax.set_title(f"NLCD 95 marsh halved (green, {info['marsh_km2']:.1f} km2); olive = NLCD 95 left alone", fontsize=9)
    ax.set_xticks([]); ax.set_yticks([])
    fig.savefig(D / "fig/marsh_overlay.png", dpi=90, bbox_inches="tight")


if __name__ == "__main__":
    main()
