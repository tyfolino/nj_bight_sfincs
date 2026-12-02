#!/usr/bin/env python
"""Step 4: apply the rule to the 12.5 m samples, write candidate refinement polygons per
channel, count the faces each variant adds on the frozen nj2 mesh (qtcount.py, hydromt's
rules, checked: frozen mesh reproduced exactly, capemay_ebb_12m record 182,044 vs 184,168
level-4 faces), estimate the time step and the runtime. Read-only on every input; writes only
in this log dir."""
from pathlib import Path
import geopandas as gpd, numpy as np, pandas as pd, shapely, json, sys
sys.path.insert(0, str(Path(__file__).parent))
from qtcount import QT

HERE = Path(__file__).parent
W = Path("/scratch/tpj8/nhdplus_hr/work")
CRS = 32618; G = 9.81
T0 = 11182.0          # 2.0 premier, nj2w_bed2012, 64 threads (sfincs.log Total time)
FLOW = 0.674          # momentum + continuity + meteo + infiltration + structures + bnd + wavemaker
DT0 = 0.830           # nj2 min-dt estimate (refinement README); logged average 0.840
ACTIVE0 = 4_300_646

S = pd.read_parquet(W / "samples.parquet")
S = S[S.width_src != "open_water"].copy()
ZFLOOR = -4.5   # time-step floor: 0.5 * 12.5 / sqrt(g * (1 + 4.5)) = 0.85 s >= today's 0.83 s
import rasterio
sys.path.insert(0, str(HERE))
from s2_widths import sample_fast
with rasterio.open(HERE.parents[1] / "data/elevation_nj2/bed_nj2_coarse_25m.tif") as r:
    arr = r.read(1)
    S["bed5"] = np.nanmin(np.array([sample_fast(r, S.x.values + a, S.y.values + b, arr)
                                     for a in (-25, -12.5, 0, 12.5, 25) for b in (-25, -12.5, 0, 12.5, 25)]), axis=0)
S["deep"] = S.bed5 < ZFLOOR
S["tidal"] = S.bed_min < 1.0
S["da10"] = S.totdasqkm >= 10
lpname = (S.dropna(subset=["gnis_name"]).groupby("levelpathi").gnis_name
          .agg(lambda s: s.value_counts().index[0]))
S["chan"] = S.levelpathi.map(lpname)
S["chan"] = S.chan.fillna("unnamed_lp" + S.levelpathi.astype(str))


def h_storm(df):
    """water depth used for the time-step estimate: +1 m water on tidal ground (the
    refinement README's convention), bankfull depth + 1 m of overbank above the tide."""
    # bankfull depth from a DA no larger than the one the WIDTH implies (Bieger APL width curve
    # inverted): NHDPlus TotDASqKm routes the Delaware's 17,500 km2 down the D&R Canal into the
    # Assunpink, which would make a 14 m creek 5.5 m deep
    da_w = (np.maximum(df.width.values, 0.5) / 2.22) ** (1 / 0.363)
    dbf = 0.24 * np.minimum(df.totdasqkm.values, da_w) ** 0.323
    return np.where(df.bed5 < 1.0, 1.0 - df.bed5, dbf + 1.0)


VARIANTS = {
    # name: (selector, use 6.25 m)
    "A12   inflow, 12.5 m": (lambda d: d.inflow, False),
    "A12+6 inflow, 12.5 + 6.25 m": (lambda d: d.inflow, True),
    "B12   inflow + DA>=10 km2 creeks, 12.5 m": (lambda d: d.inflow | d.da10, False),
    "C12   inflow + MOTF creeks, 12.5 m": (lambda d: d.inflow | d.motf, False),
    "D12   inflow + tidal creeks, 12.5 m": (lambda d: d.inflow | d.tidal, False),
    "E12   every NHDPlus HR channel >= 2 km2, 12.5 m": (lambda d: np.ones(len(d), bool), False),
    "E12+6 every channel, 12.5 + 6.25 m": (lambda d: np.ones(len(d), bool), True),
}


def polys(sel, buf, w_hi, w_lo=0.0):
    d = sel[(sel.width < w_hi) & (sel.width >= w_lo) & ~sel.deep]
    pts = shapely.points(d.x.values, d.y.values)
    out = []
    for ch, idx in d.groupby("chan").indices.items():
        if len(idx) * 12.5 < 100.0:  # a run under 100 m is a bridge / island artefact
            continue
        g = shapely.union_all(shapely.buffer(pts[idx], buf, quad_segs=4))
        out.append((ch, g, len(idx) * 12.5 / 1e3, float(np.median(d.width.values[idx])),
                    " ".join(sorted(set(" ".join(d.src_sites.values[idx]).split())))))
    return out


def run(name, sel_fn, six, buf12=25.0, buf6=12.5, q=None, write=False):
    sel = S[sel_fn(S)]
    p12 = polys(sel, buf12, 25.0)
    p6 = polys(sel, buf6, 12.5) if six else []
    q.reset()
    if p12:
        q.refine(shapely.union_all([g for _, g, *_ in p12]), 5)
    if p6:
        q.refine(shapely.union_all([g for _, g, *_ in p6]), 6)
    q.balance()
    add = q.added_faces()
    d12 = sel[(sel.width < 25) & ~sel.deep]; d6 = sel[(sel.width < 12.5) & ~sel.deep] if six else sel.iloc[:0]
    dt12 = 0.5 * 12.5 / np.sqrt(G * np.maximum(h_storm(d12), 0.1)) if len(d12) else np.array([9.9])
    dt6 = 0.5 * 6.25 / np.sqrt(G * np.maximum(h_storm(d6), 0.1)) if len(d6) else np.array([9.9])
    dtmin = float(min(dt12.min(), dt6.min(), DT0))
    F = (ACTIVE0 + add) / ACTIVE0
    rt = T0 * (FLOW * F * DT0 / dtmin + (1 - FLOW) * F)
    row = {"variant": name, "km_12.5": round(len(d12) * 12.5 / 1e3, 1),
           "km_6.25": round(len(d6) * 12.5 / 1e3, 1), "channels": d12.chan.nunique(),
           "added_faces": add, "faces_total": 5_181_372 + add, "pct": round(100 * add / 5_181_372, 1),
           "dt12_min": round(float(dt12.min()), 3), "n12_below_0.83": int((dt12 < DT0).sum()),
           "dt6_min": round(float(dt6.min()), 3) if six else None,
           "n6_below_0.83": int((dt6 < DT0).sum()) if six else None,
           "dt_model": round(dtmin, 3), "runtime_h": round(rt / 3600, 2),
           "runtime_x": round(rt / T0, 2), "per_level": q.delta()}
    if write:
        feats = []
        for lev, plist, buf in ((4, p12, buf12), (5, p6, buf6)):
            for ch, g, km, wmed, sites in plist:
                feats.append({"name": f"river_{lev}_{ch}", "refinement_level": lev, "zmin": -100.0,
                              "zmax": 100.0, "channel": ch, "km": round(km, 2),
                              "width_median_m": round(wmed, 1), "sources": sites,
                              "why": (f"{12.5 if lev == 4 else 6.25} m within {buf:g} m of the NHDPlus HR "
                                      f"centreline where the channel is narrower than "
                                      f"{25 if lev == 4 else 12.5} m (NHD area 2 x bank distance, else "
                                      f"Bieger 2015 bankfull width); variant {name.split()[0]}"),
                              "geometry": g})
        gdf = gpd.GeoDataFrame(feats, crs=CRS).to_crs(4326)
        gdf.to_file(HERE / f"refine_rivers_{name.split()[0].replace('+', 'p')}.geojson", driver="GeoJSON")
    return row


if __name__ == "__main__":
    q = QT(5)
    rows = []
    for name, (fn, six) in VARIANTS.items():
        r = run(name, fn, six, q=q, write=name.split()[0] in ("A12", "A12+6", "B12", "C12"))
        print(r, flush=True); rows.append(r)
    # cheaper alternative: v4's 25 m narrow-channel rule (w < 50 m, +-50 m) WITHOUT its +3 m gate,
    # on the inflow channels only
    sel = S[S.inflow & (S.width < 50)]
    q.reset(); g25 = polys(sel, 50.0, 50.0)
    q.refine(shapely.union_all([g for _, g, *_ in g25]), 4); q.balance()
    add = q.added_faces(); F = (ACTIVE0 + add) / ACTIVE0
    r = {"variant": "A25   inflow, 25 m (v4 rule, no +3 m gate)", "km_25": round(len(sel[~sel.deep]) * 12.5 / 1e3, 1),
         "channels": sel.chan.nunique(), "added_faces": add, "faces_total": 5_181_372 + add,
         "pct": round(100 * add / 5_181_372, 1), "dt_model": DT0,
         "runtime_h": round(T0 * F / 3600, 2), "runtime_x": round(F, 2), "per_level": q.delta()}
    print(r, flush=True); rows.append(r)
    for b in (37.5, 50.0):
        r = run(f"A12   buffer {b:g} m", VARIANTS["A12   inflow, 12.5 m"][0], False, buf12=b, q=q)
        print(r, flush=True); rows.append(r)
    pd.DataFrame(rows).to_csv(HERE / "variants.csv", index=False)
