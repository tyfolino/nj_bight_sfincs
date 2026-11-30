"""Manning n from NLCD 2025 with 1.1.0's rules, unchanged (2026-11-12, round c).

    python -I logs/modern_round_c_2026-11-12/build_manning_2025.py

1.1.0's roughness (docs/MODEL.md, logs/modern_bed_b_2026-11-06/build_modern_b.slurm):
  base   hydromt reclass of Domain.landcover (nlcd_2012_v4) with data/roughness/NLCD_CONUS_mapping.csv
  then   rebuild_subgrid.py --manning-overlay manning_developed_v4 --manning-overlay manning_water_v4
                            --manning-overlay manning_channel_v4e      (later wins, nearest, where valid)
  manning_developed_v4 = logs/developed_manning_2026-11-03/build_overlay.py: NLCD 22-24 inside NJ (Census cb_2023
  STATEFP 34) -> 0.04, NaN elsewhere, on the NLCD grid. Water (NHD) and channel (eHydro) overlays do not read NLCD.

Writes to /scratch/.../modern_2026/derived/round_c/:
  manning_developed_2025_v4.tif   build_overlay.py's rule on NLCD 2025 (same grid / CRS / nodata NaN / profile)
  manning_nlcd_{2012,2025}_v4.tif base reclass n (float32, NaN = NLCD NoData 250), for reading only: the model
                                  reclasses at build time from the land-cover raster itself (nlcd_2025 = the
                                  modern_2026/nlcd/nlcd_2025_C1V2_v4.tif clip, already on nlcd_2012_v4's grid)
  manning_eff_{2012,2025}_v4.tif  base + the three overlays, sampled at the 30 m NLCD pixel centres (nearest):
                                  the n the model sees, at 30 m, for the change accounting only
and change tables in this dir (manning_change.txt, landcover_class_area.csv, manning_change_by_municipality.csv).
"""
from pathlib import Path

import numpy as np
import pandas as pd
import pyproj  # noqa: F401
import geopandas as gpd
import rasterio
from rasterio.enums import Resampling
from rasterio.features import rasterize
from rasterio.vrt import WarpedVRT

REPO = Path("/cache/home/tpj8/nj_bight_sfincs")
HERE = REPO / "logs/modern_round_c_2026-11-12"
M26 = Path("/scratch/tpj8/nj_bight_sfincs_data/modern_2026")
RC = M26 / "derived/round_c"
N_DEV = 0.04
L = []


def p(*a):
    s = " ".join(str(x) for x in a)
    print(s, flush=True)
    L.append(s)


tbl = pd.read_csv(REPO / "data/roughness/NLCD_CONUS_mapping.csv")
NMAP = dict(zip(tbl.NLCD, tbl.N))
DESC = dict(zip(tbl.NLCD, tbl.description))

ref = REPO / "data/roughness_v4/nlcd_2012_v4.tif"
with rasterio.open(ref) as s:
    a12v1 = s.read(1)
    prof = s.profile
L12 = M26 / "nlcd/nlcd_2012_C1V2_v4.tif"
L25 = M26 / "nlcd/nlcd_2025_C1V2_v4.tif"
with rasterio.open(L12) as s:
    assert s.transform == prof["transform"] and s.shape == a12v1.shape and s.crs == prof["crs"], "grid differs"
    a12 = s.read(1)
with rasterio.open(L25) as s:
    assert s.transform == prof["transform"] and s.shape == a12v1.shape and s.crs == prof["crs"], "grid differs"
    a25 = s.read(1)
    nod = s.nodata
p(f"grid {a12.shape} res {prof['transform'].a} m, nodata {prof.get('nodata')} / {nod}; same grid as nlcd_2012_v4: yes")
p(f"nlcd_2012_v4 (C1V1) vs C1V2 2012: {(a12v1 != a12).sum()} px differ")
px_km2 = abs(prof["transform"].a * prof["transform"].e) / 1e6

# NJ mask (build_overlay.py's exact source) and the 1.1.0 ring
st = gpd.read_file("zip://" + str(REPO / "logs/power_exposure_2026-11-02/census/cb_2023_us_state_500k.zip"))
nj = st[st.STATEFP == "34"].to_crs(prof["crs"])
in_nj = rasterize(((g, 1) for g in nj.geometry), out_shape=a12.shape, transform=prof["transform"],
                  fill=0, dtype="uint8") == 1
ring = gpd.read_file(REPO / "data/region_v4_hot_plus.geojson").to_crs(prof["crs"])
in_ring = rasterize(((g, 1) for g in ring.geometry), out_shape=a12.shape, transform=prof["transform"],
                    fill=0, dtype="uint8") == 1

# 1. the developed overlay, build_overlay.py's rule, 2025 classes
with rasterio.open(REPO / "data/roughness_v4/manning_developed_v4.tif") as s:
    dev12_file = s.read(1)
    dprof = s.profile
dev12 = np.where(np.isin(a12v1, (22, 23, 24)) & in_nj, N_DEV, np.nan).astype("float32")
same = np.array_equal(np.isnan(dev12), np.isnan(dev12_file)) and np.allclose(
    dev12[~np.isnan(dev12)], dev12_file[~np.isnan(dev12_file)])
p(f"rule check: build_overlay.py on nlcd_2012_v4 reproduces manning_developed_v4.tif: {same}")
dev25 = np.where(np.isin(a25, (22, 23, 24)) & in_nj, N_DEV, np.nan).astype("float32")


def write(arr, name, base=dprof):
    out = RC / name
    tmp = out.with_name(out.stem + ".partial.tif")
    with rasterio.open(tmp, "w", **base) as d:
        d.write(arr, 1)
    tmp.replace(out)
    p(f"wrote {out}")


write(dev25, "manning_developed_2025_v4.tif")
p(f"developed overlay: 2012 {np.isfinite(dev12).sum() * px_km2:.1f} km2 -> 2025 {np.isfinite(dev25).sum() * px_km2:.1f} km2"
  f" (NJ, whole clip)")


# 2. base reclass
def reclass(a):
    n = np.full(a.shape, np.nan, "float32")
    for c, v in NMAP.items():
        n[a == c] = v
    return n


n12, n25 = reclass(a12v1), reclass(a25)
write(n12, "manning_nlcd_2012_v4.tif")
write(n25, "manning_nlcd_2025_v4.tif")


# 3. effective n at 30 m: base -> developed -> water -> channel (later wins, where valid)
def sample(path):
    with rasterio.open(path) as s:
        with WarpedVRT(s, crs=prof["crs"], transform=prof["transform"], width=a12.shape[1],
                       height=a12.shape[0], resampling=Resampling.nearest, src_nodata=s.nodata,
                       nodata=np.nan, dtype="float32") as v:
            x = v.read(1).astype("float32")
    x[~np.isfinite(x) | (x <= 0)] = np.nan
    return x


wat = sample(REPO / "data/elevation_v4/inland_water/manning_water_v4.tif")
chn = sample(REPO / "data/elevation_v4/riverbeds/manning_channel_v4e.vrt")
p(f"water overlay valid {np.isfinite(wat).sum() * px_km2:.1f} km2, channel overlay valid {np.isfinite(chn).sum() * px_km2:.1f} km2 (30 m sample)")


def eff(n, dev):
    e = n.copy()
    for o in (dev, wat, chn):
        m = np.isfinite(o)
        e[m] = o[m]
    return e


e12, e25 = eff(n12, dev12), eff(n25, dev25)
write(e12, "manning_eff_2012_v4.tif")
write(e25, "manning_eff_2025_v4.tif")

# 4. accounting, inside the 1.1.0 ring (region_v4_hot_plus) and both years valid
valid = in_ring & (a12v1 != 250) & (a25 != 250)
p(f"\n1.1.0 ring (region_v4_hot_plus): {in_ring.sum() * px_km2:.0f} km2, both years valid {valid.sum() * px_km2:.0f} km2"
  f" (of which NJ {(valid & in_nj).sum() * px_km2:.0f})")
chg = valid & (a12v1 != a25)
p(f"class changed: {chg.sum() * px_km2:.1f} km2 ({chg.sum() / valid.sum() * 100:.2f} %); in NJ {(chg & in_nj).sum() * px_km2:.1f}")
rows = []
for c in sorted(NMAP):
    r = dict(nlcd=c, desc=DESC[c], n=NMAP[c],
             km2_2012=((a12v1 == c) & valid).sum() * px_km2, km2_2025=((a25 == c) & valid).sum() * px_km2,
             nj_km2_2012=((a12v1 == c) & valid & in_nj).sum() * px_km2,
             nj_km2_2025=((a25 == c) & valid & in_nj).sum() * px_km2)
    r["d_km2"] = r["km2_2025"] - r["km2_2012"]
    r["nj_d_km2"] = r["nj_km2_2025"] - r["nj_km2_2012"]
    rows.append(r)
ct = pd.DataFrame(rows)
ct.to_csv(HERE / "landcover_class_area.csv", index=False, float_format="%.3f")
p("\nArea per class in the 1.1.0 ring (km2), 2012 -> 2025:")
p(ct.to_string(index=False, float_format=lambda v: f"{v:.2f}"))

dnb = np.where(valid, n25 - n12, 0)
dne = np.where(valid, e25 - e12, 0)
for lab, d in (("base NLCD reclass", dnb), ("EFFECTIVE (base + developed / water / channel overlays)", dne)):
    m = d != 0
    p(f"\nn changes, {lab}: {m.sum() * px_km2:.1f} km2 (NJ {(m & in_nj).sum() * px_km2:.1f}); "
      f"up {(d > 0).sum() * px_km2:.1f}, down {(d < 0).sum() * px_km2:.1f}; mean dn where changed {d[m].mean():+.4f}; "
      f"|dn| >= 0.05: {(np.abs(d) >= 0.05).sum() * px_km2:.1f} km2")

# transitions that change the effective n
t = pd.DataFrame({"f": a12v1[chg], "t": a25[chg], "dn": dne[chg], "nj": in_nj[chg]})
tt = t.groupby(["f", "t"]).agg(km2=("dn", "size"), nj_km2=("nj", "sum"), dn_mean=("dn", "mean"),
                               dn_changed_km2=("dn", lambda s: (s != 0).sum())).reset_index()
tt[["km2", "nj_km2", "dn_changed_km2"]] *= px_km2
tt["from"] = tt.f.map(DESC)
tt["to"] = tt.t.map(DESC)
tt = tt.sort_values("km2", ascending=False)
tt.to_csv(HERE / "landcover_transitions_ring.csv", index=False, float_format="%.4f")
p("\nTop transitions in the ring (km2; dn = effective, after overlays):")
p(tt.head(15)[["from", "to", "km2", "nj_km2", "dn_changed_km2", "dn_mean"]].to_string(
    index=False, float_format=lambda v: f"{v:.3f}"))

# where: NJ municipalities (county subdivisions)
mu = gpd.read_file("zip://" + str(M26 / "census/cb_2023_34_cousub_500k.zip")).to_crs(prof["crs"])
mu = mu.reset_index(drop=True)
mid = rasterize(((g, i + 1) for i, g in enumerate(mu.geometry)), out_shape=a12.shape,
                transform=prof["transform"], fill=0, dtype="int32")
sel = valid & (mid > 0)
df = pd.DataFrame({"m": mid[sel], "chg": chg[sel], "dn": dne[sel] != 0, "dev_new": (~np.isin(a12v1[sel], (21, 22, 23, 24)))
                   & np.isin(a25[sel], (21, 22, 23, 24))})
g = df.groupby("m").sum() * px_km2
g.index = [mu.NAME[i - 1] + f" ({mu.COUNTYFP[i - 1]})" for i in g.index]
g.columns = ["class_changed_km2", "n_changed_km2", "newly_developed_km2"]
g = g.sort_values("n_changed_km2", ascending=False)
g.to_csv(HERE / "manning_change_by_municipality.csv", float_format="%.3f")
p("\nTop NJ municipalities (in ring) by area where effective n changes (km2; name (county FIPS)):")
p(g.head(15).to_string(float_format=lambda v: f"{v:.2f}"))
(HERE / "manning_change.txt").write_text("\n".join(L) + "\n")
