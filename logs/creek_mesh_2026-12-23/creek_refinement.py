"""TRIAL refinement file: the frozen mesh's own file (refinement_b000.geojson) with ONLY the narrow_channels rows replaced.
    python creek_refinement.py check          today's rule rebuilt by this code must equal the rows in the file
    python creek_refinement.py build <out>    25 m cells within 50 m of every named channel whose MEDIAN width over 1 km is < 100 m
Same sources, buffer, bed gate (< +3 m) and clip as rivers_rule.py. Writes only <out>."""
import sys
import nj_sfincs  # noqa: F401
import geopandas as gpd, numpy as np, pandas as pd, shapely
W = "/scratch/tpj8/grid_rules_2026-12-20_rulebed/rivers_work/"
SRC = "/scratch/tpj8/engine_gate/mesh_buffer_2026-12-22/refinement_b000.geojson"
STEP, BUF = 25.0, 50.0
def band(max_w, win):
    fl, ar = gpd.read_parquet(W + "fl.parquet"), gpd.read_parquet(W + "area.parquet")
    AREA = shapely.union_all(gpd.read_parquet(W + "area_mask.parquet").geometry.values); shapely.prepare(AREA)
    named = fl[(fl.FType == 558) & fl.GNIS_Name.notna()]; named = named[named.intersects(AREA.buffer(100.0))]
    polys = ar.geometry.make_valid().values; tree = shapely.STRtree(polys); lines = shapely.line_merge(shapely.union_all(named.geometry.values))
    pts, sw, sw0 = [], 0, 0
    for ln in getattr(lines, "geoms", [lines]):
        if ln.length < STEP: continue
        near = polys[tree.query(ln.buffer(max_w))]
        if not len(near): continue
        water = shapely.union_all(near); shapely.prepare(water)
        p = shapely.line_interpolate_point(ln, np.arange(0.0, ln.length, STEP)); inside = shapely.contains(water, p)
        w = np.where(inside, 2 * shapely.distance(water.boundary, p), np.nan)
        wm = pd.Series(w).rolling(win, center=True, min_periods=1).median().values if win > 1 else w
        k = inside & (wm < max_w); k0 = inside & (w < 50); sw += int(np.abs(np.diff(k.astype(int))).sum()); sw0 += int(np.abs(np.diff(k0.astype(int))).sum())
        pts.append(p[k])
    pts = np.concatenate(pts); pts = pts[shapely.intersects(shapely.buffer(pts, BUF), AREA)]
    g = shapely.union_all(shapely.buffer(pts, BUF)).intersection(AREA)
    print(f"max width {max_w:g} m, median over {win} samples: {len(pts) * STEP / 1e3:,.0f} km of channel, {g.area / 1e6:,.1f} km2, on/off switches {sw:,} (today's rule {sw0:,})", flush=True)
    return g
ref = gpd.read_file(SRC); old = ref[ref.name.str.startswith("narrow_channels")]; print(f"{len(ref):,} rows, {len(old):,} narrow_channels rows, {old.area.sum() / 1e6:,.1f} km2")
if sys.argv[1] == "check":
    g, o = band(50.0, 1), shapely.union_all(old.geometry.values); d = g.symmetric_difference(o).area
    print(f"CHECK difference {d:,.0f} m2 of {o.area:,.0f}: {'SAME' if d < 1e-5 * o.area else 'DIFFERENT'}"); sys.exit(d >= 1e-5 * o.area)
g = band(100.0, 41); parts = [p for p in getattr(g, "geoms", [g]) if p.geom_type == "Polygon" and p.area > 1]
new = gpd.GeoDataFrame({"name": [f"narrow_channels_{i}" for i in range(len(parts))], "refinement_level": 3, "zmin": -100.0, "zmax": 3.0, "why": "TRIAL 12-23: 25 m within 50 m of named channels whose 1 km median width is under 100 m"}, geometry=parts, crs=ref.crs)
i0 = old.index.min(); assert (old.index == np.arange(i0, i0 + len(old))).all()
out = gpd.GeoDataFrame(pd.concat([ref.loc[:i0 - 1], new, ref.loc[i0 + len(old):]], ignore_index=True), geometry="geometry", crs=ref.crs)[ref.columns]
out.to_file(sys.argv[2], driver="GeoJSON"); print(f"wrote {sys.argv[2]}: {len(out):,} rows, {len(new):,} narrow_channels rows")
