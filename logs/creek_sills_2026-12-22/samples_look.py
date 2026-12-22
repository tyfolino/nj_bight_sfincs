"""Along-river look at the Cohansey / Christina / Murderkill level paths in pass 1: thalweg, its source, MLLW (seconds)."""
import nj_sfincs  # noqa: F401
import numpy as np, pandas as pd, rasterio
O = "/scratch/tpj8/nj_bight_sfincs_data/bed_rules_nj3r/"
S = pd.read_parquet(O + "r5/channel_samples.parquet")
V = pd.read_parquet(O + "r5/nhd_vaa.parquet").set_index("NHDPlusID")
S["lp"], S["hs"] = S.nid.map(V.LevelPathI), S.nid.map(V.HydroSeq)
S["k"] = np.arange(len(S))
print(len(S), "samples", S.lp.nunique(), "paths; cols", list(S.columns))
R = {k: rasterio.open(O + p) for k, p in dict(z="products/2012/pass1.tif", s="products/2012/pass1_src.tif", t="datums/tidal_nj3r.tif", ml="datums/mllw_navd88_nj3r.tif", hh="datums/mhhw_navd88_nj3r.tif", es="products/2012/r3_enc_src.tif").items()}
print({k: (r.res, r.crs.to_epsg(), r.nodata) for k, r in R.items()})
for name, X, Y in (("Greenwich", 469830, 4359416), ("Newport", 447827, 4395817), ("Frederica", 460320, 4318054), ("Sluice", 514498, 4334766), ("Bowers", 465610, 4323321)):
    j = np.hypot(S.x - X, S.y - Y).idxmin()
    g = S[S.lp == S.lp[j]].sort_values(["hs", "k"], ascending=[True, False])
    xy = list(zip(g.x, g.y))
    v = {k: np.array([q[0] for q in r.sample(xy)], float) for k, r in R.items()}
    d = np.r_[0, np.cumsum(np.hypot(np.diff(g.x), np.diff(g.y)))] / 1e3
    print(f"\n{name}: path {S.lp[j]:.0f}, {len(g)} samples, {d[-1]:.1f} km from its mouth; gauge at km {d[list(g.index).index(j)]:.1f}")
    v = pd.DataFrame(v | {"km": d}).assign(b=lambda q: (q.km // 2).astype(int) * 2)
    v = v.where(np.abs(v) < 900)
    print(v.groupby("b").agg(z=("z", "median"), src=("s", lambda a: a.mode().iat[0] if a.notna().any() else -1), enc=("es", lambda a: a.mode().iat[0] if a.notna().any() else -1), tidal=("t", "mean"), ml=("ml", "median"), hh=("hh", "median")).round(2).head(26).T.to_string())
