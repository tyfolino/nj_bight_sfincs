"""The nj30 freeze, step 1 (light): the 3 km shore end written into nj30's own design files, and the frozen mesh = the rebuild's candidate + the 599 tested mask flags. Refuses to overwrite."""
import csv, json, os, shutil, sys
from pathlib import Path
import netCDF4, numpy as np
import nj_sfincs  # noqa: F401
import geopandas as gpd, shapely
from pyproj import Transformer
R = Path("/cache/home/tpj8/nj_bight_sfincs"); sys.path.insert(0, str(R / "logs/mesh_buffer_2026-12-22")); from faces import Faces
DD = R / "data/nj30_design"; CAND = Path("/scratch/tpj8/rebuild_nj30_2026-12-22/frozen_mesh_nj30_candidate"); OUT = Path("/scratch/tpj8/nj_bight_sfincs_data/frozen_mesh_nj30")
T = Transformer.from_crs(4326, 32618, always_xy=True); I = Transformer.from_crs(32618, 4326, always_xy=True)
F = Faces(CAND / "sfincs.nc"); m0 = np.asarray(F.mask).astype(int); e = np.loadtxt(R / "logs/sandy_nj30c_2026-12-27/mask_shift3000.csv", delimiter=",", skiprows=1, dtype=int); m1 = m0.copy(); m1[e[:, 0]] = e[:, 1]
X, Y = T.transform(-75.0865, 38.7996); fc = np.flatnonzero((m0 == 2) & (np.hypot(F.x - X, F.y - Y) < 9000)); w = fc[np.argmin(np.abs(F.x[fc] - X - 4000))]; xb, D = 18, 3000  # logs/henlopen_2026-12-27/shift.py, shift.txt
# 1. the forced line: new shore end, then where it meets the old line, then the old vertices beyond it
src = (R / "data/nj3r_design/waterlevel_line_nj3r.csv").read_text().splitlines(); head = [q for q in src if q.startswith("#")]; body = [q for q in src if not q.startswith("#")]
s, j = I.transform(X + xb, Y - D), I.transform(F.x[w], F.y[w]); keep = [q for q in body[1:] if float(q.split(",")[1]) > j[0]]; print("dropped vertices:", [q.split(",")[0] for q in body[1:] if q not in keep])
new = ["# nj30 (Model 3.0) FORCED SEA LINE: nj3r's with its shore end moved 3 km down the Atlantic beach from Cape Henlopen (user 2026-12-27,", "# logs/henlopen_2026-12-27/README.md: at the headland tip the forced level pumped a false 13.8 m/s jet). cape_henlopen is the NEW end; the header below is nj3r's."]
rows = [f"cape_henlopen,{s[0]:.5f},{s[1]:.5f},,,,shore end 3 km down the beach (user 12-27)", f"cape_rejoin,{j[0]:.5f},{j[1]:.5f},,,,meets nj3r's line 4 km east of the cape"]
# 2. the area: the rule's region + the strip of sea and beach the move switches on
P = shapely.Polygon([(X - 450, Y + 150), (F.x[w], F.y[w]), (X + xb + 100, Y - D), (X + xb - 300, Y - D), (X - 450, Y - 300)]); on = (m0 == 0) & (m1 > 0); assert shapely.contains_xy(P, F.x[on], F.y[on]).all()
g = gpd.read_file(DD / "region_nj30.geojson"); u = shapely.union_all([g.to_crs(32618).geometry.iloc[0], P]); print("region", g.crs, len(g), u.geom_type, "holes", len(u.interiors), "area km2", round(g.to_crs(32618).area.iloc[0] / 1e6, 2), "->", round(u.area / 1e6, 2))
act = m1 > 0; c0 = shapely.contains_xy(g.to_crs(32618).geometry.iloc[0], F.x, F.y); c1 = shapely.contains_xy(u, F.x, F.y); print("active cells outside: rule area", int((act & ~c0).sum()), "| new area", int((act & ~c1).sum()))
for f in (DD / "waterlevel_line_nj30.csv", DD / "region_nj30_cape.geojson", OUT): assert not f.exists(), f
(DD / "waterlevel_line_nj30.csv").write_text("\n".join(new + head + [body[0]] + rows + keep) + "\n")
gpd.GeoDataFrame(geometry=[u], crs=32618).to_crs(g.crs).to_file(DD / "region_nj30_cape.geojson", driver="GeoJSON")
with open(DD / "mask_cape_3km.csv", "w", newline="") as fh:
    q = csv.writer(fh); q.writerow(["face", "x_utm18", "y_utm18", "flag_built", "flag_frozen"]); q.writerows([int(k), f"{F.x[k]:.1f}", f"{F.y[k]:.1f}", int(m0[k]), int(m1[k])] for k in e[:, 0])
# 3. the frozen mesh
shutil.copytree(CAND, OUT)
with netCDF4.Dataset(OUT / "sfincs.nc", "a") as d: m = d["mask"][:]; m[e[:, 0]] = e[:, 1]; d["mask"][:] = m
gpd.read_file(DD / "region_nj30_cape.geojson").to_file(OUT / "gis/region.geojson", driver="GeoJSON"); (OUT / "MASK_EDIT.txt").write_text("mask = the rebuild's (611bceaa94738d01) + data/nj30_design/mask_cape_3km.csv (599 cells). A re-build from the rules must be checked against this mask.\n")
G = Faces(OUT / "sfincs.nc"); print("mask counts", {k: int((np.asarray(G.mask) == k).sum()) for k in range(4)}, "changed", int((np.asarray(G.mask) != m0).sum()))
L = R / "data/frozen_mesh_nj30"; assert not L.exists(); os.symlink(OUT, L)
from nj_sfincs import premier  # noqa: E402
print("FINGERPRINT", premier.domain_fingerprint(OUT))
