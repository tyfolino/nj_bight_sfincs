"""The built smooth row against the pixel estimate `shore` (variants.py): same ground? (~20 s)"""
import nj_sfincs  # noqa: F401
import geopandas as gpd
import numpy as np
import rasterio
from rasterio.features import rasterize

g = gpd.read_file("/scratch/tpj8/surf_zone_2026-12-22/refinement_nj3r_smooth.geojson", where="name LIKE 'r3_surf%'")
o = gpd.read_file("data/nj3r_design/refinement_nj3r.geojson", where="name LIKE 'r3_surf%'")
print(len(g), "rows, valid:", bool(g.is_valid.all()), "| types", set(g.geom_type), "| gate", g.zmin.unique(), g.zmax.unique())
x0, y0, x1, y1 = o.total_bounds
with rasterio.open("/scratch/tpj8/nj_bight_sfincs_data/bed_rules_nj3r/bed25/bed25_min_lower.tif") as s:
    w = rasterio.windows.from_bounds(x0, y0, x1, y1, s.transform).round_offsets().round_lengths()
    z, T = s.read(1, window=w), s.window_transform(w)
r = lambda q: rasterize([(k, 1) for k in q.geometry], z.shape, transform=T, dtype="uint8").astype(bool)
ok = np.isfinite(z) & (np.abs(z) < 500)
new, old = r(g) & ok & (z <= 3), r(o) & ok & (z <= 3) & (z >= -8)
k = 625 / 1e6
print(f"25 m ground from this row: raw {old.sum() * k:.1f} km2, smooth {new.sum() * k:.1f} km2, dropped {(old & ~new).sum() * k:.1f}, added {(new & ~old).sum() * k:.1f}")
print(f"net 25 m cells {(new.sum() - old.sum()):+,d}; deepest ground added {-z[new & ~old].min():.1f} m")
