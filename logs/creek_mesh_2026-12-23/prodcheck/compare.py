"""The edited production rule against the refinement file of the tested creek mesh, and the 12.5 m band against the frozen mesh's."""
import nj_sfincs  # noqa: F401
import geopandas as gpd, shapely
P = "logs/creek_mesh_2026-12-23/prodcheck/step1d/rivers/"
t = gpd.read_file("/scratch/tpj8/engine_gate/creek_mesh_2026-12-23/refinement_creek.geojson")
for lab, f, pre in (("creek band", "narrow_channels_rule.geojson", "narrow_channels"), ("12.5 m band", "a12_rule.geojson", "river_4")):
    n, o = gpd.read_file(P + f), t[t.name.str.startswith(pre)]
    a, b = shapely.union_all(n.geometry.values), shapely.union_all(o.geometry.values)
    d = a.symmetric_difference(b).area
    print(f"{lab}: {len(n)} rows vs {len(o)}; {a.area/1e6:.3f} vs {b.area/1e6:.3f} km2; differ on {d:,.0f} m2 ->", "SAME" if d < 1e-4 * b.area else "DIFFERENT")
