#!/usr/bin/env python
"""Calm-tide boundary for Model 3.0 (nj3r_bed2012), offset 0 (p000), 2026-12-21. A HEAD START: no arm, no staging.

nj3r's forced line has 246 support points = nj2's 244 (same NACCS save points, same lon / lat, same x / y bit for bit)
+ 2 new ones: 11325 (ocean, inserted off the Barnegat Inlet ebb shoal, user 12-19) and 5475 (admitted at the Delaware
mouth / Cape Henlopen by the 2 km rule on nj3r's mask). The file is, column by column:

    244 shared points  = nj2's boundary B p000 (`nj2_noaacuts/..._noaacuts_nj2_p000.nc`, the paper's 0 ft rung source):
                         EC2015 at the 215 sea points, NOAA at the 16 Hell Gate + 13 Hudson cut points
                         (logs/noaa_cuts_2026-11-23/make_tide_noaacuts.py) -- COPIED, asserted array-equal
    2 new points       = EC2015 (37 constituents + 10 inferred minors, no Sa / Ssa) + VDatum LMSL->NAVD88 from the
                         offline grids, by the SAME code path as logs/slr_2_0_2026-11-22/make_tide_nj2.py (its locate /
                         infer / grid_offsets copied verbatim, tidelib.synth)

The code path is CHECKED first: re-synthesised at all 246 points, it must reproduce nj2's EC2015 p000 at the 215 shared
sea points (<= 1e-9 m) before its two new columns are used.

Time axis = nj2's: minutes since 2012-10-12 00:00, every 15 min to 11-13 00:00 (3073 steps). x / y / stations /
spatial_ref = the STAGED nj3r boundary's (calm.install_tide_boundary requires array_equal). Writes only NEW files
(refuses to overwrite a differing one).

    python -I logs/nj3r_tide_2026-12-21/make_tide_nj3r.py
"""

import hashlib
import json
import os
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pyproj
import xarray as xr
from scipy.spatial import cKDTree

R = Path("/cache/home/tpj8/nj_bight_sfincs")
HERE = R / "logs/nj3r_tide_2026-12-21"
sys.path.insert(0, str(R / "logs/modern_bed_2026-10-30/tide"))
sys.path.insert(0, str(R))
import tidelib as tl  # noqa: E402

os.environ.setdefault("NJ_DOMAIN", "nj3r_bed2012")
from nj_sfincs import domain  # noqa: E402

TIDE = Path("/scratch/tpj8/nj_bight_sfincs_data/modern_2026/derived/tide")
OUT = TIDE / "nj3r"
EC = TIDE / "_ec2015/ec2015_box.npz"
NJ2_EC = TIDE / "nj2/sfincs_netbndbzsbzifile_tide_ec2015_nj2_p000.nc"
NJ2_B = TIDE / "nj2_noaacuts/sfincs_netbndbzsbzifile_tide_noaacuts_nj2_p000.nc"
NJ2_PAPER = R / "data/nj2_design/tide_slr_2026-11-30/sfincs_netbndbzsbzifile_tide_noaacuts_nj2_p000.nc"
STAGED3 = R / "experiments/nj3r_bed2012/p4-nowaves+river-iv+struct-registry2012/sfincs_netbndbzsbzifile.nc"
NACCS3 = R / "data/gtsm/naccs_sandy_nj3r.nc"
NACCS2 = R / "data/gtsm/naccs_sandy_nj2.nc"
POINTS244 = R / "logs/slr_2_0_2026-11-22/points_244.csv"
VCACHE = R / "data/NACCS/vdatum_lmsl_navd88.csv"
VCACHE3 = R / "logs/nj3r_first_runs_2026-12-20/naccs/vdatum_lmsl_navd88_nj3r.csv"
LINE3 = R / "data/nj3r_design/waterlevel_line_nj3r.csv"
DST = OUT / "sfincs_netbndbzsbzifile_tide_noaacuts_nj3r_p000.nc"
to_utm = pyproj.Transformer.from_crs(4326, 32618, always_xy=True)


def md5(p):
    return hashlib.md5(Path(p).read_bytes()).hexdigest()


# ---------------------------------------------------------------- EC2015 at points (copied from make_tide_nj2.py)
d = np.load(EC)
lon, lat, tri = d["lon"], d["lat"], d["tri"]
names = [tl.canon(str(n)) for n in d["names"]]
hc = d["amp"].astype(np.float64) * np.exp(-1j * np.radians(d["pha"].astype(np.float64)))
im2 = names.index("m2")
wet = d["amp"][:, im2] > 0.02
cos0 = np.cos(np.radians(39.5))
cen = np.c_[lon[tri].mean(1) * cos0, lat[tri].mean(1)]
ctree = cKDTree(cen)
ntree = cKDTree(np.c_[lon[wet] * cos0, lat[wet]])
iwet = np.flatnonzero(wet)


def locate(plon, plat):
    out = np.zeros((len(plon), hc.shape[1]), complex)
    how, km = [], []
    for k, (x, y) in enumerate(zip(plon, plat)):
        dn, inn = ntree.query([x * cos0, y])
        km.append(dn * 111.2)
        _, cand = ctree.query([x * cos0, y], k=64)
        found = False
        for c in cand:
            n = tri[c]
            a = np.c_[lon[n], lat[n], np.ones(3)].T
            try:
                w = np.linalg.solve(a, [x, y, 1.0])
            except np.linalg.LinAlgError:
                continue
            if (w >= -1e-9).all():
                ok = wet[n]
                if ok.all():
                    out[k] = (w[:, None] * hc[n]).sum(0)
                    how.append("element")
                elif ok.any():
                    ww = w * ok
                    if ww.sum() > 0:
                        out[k] = ((ww / ww.sum())[:, None] * hc[n]).sum(0)
                        how.append("element-partwet")
                    else:
                        out[k] = hc[iwet[inn]]
                        how.append("nearest-wet")
                else:
                    out[k] = hc[iwet[inn]]
                    how.append("nearest-wet")
                found = True
                break
        if not found:
            out[k] = hc[iwet[inn]]
            how.append("outside-mesh")
    return out, how, np.array(km)


def tpot(c):
    return float(tl.ptc._constituent_parameters(c)[0])


def tfreq(c):
    return float(tl.ptc._constituent_parameters(c)[2])


ANCH = {2: ["n2", "m2", "s2"], 1: ["q1", "o1", "k1"]}
MINOR = {2: ["2n2", "mu2", "nu2", "lambda2", "l2", "t2"], 1: ["2q1", "rho1", "j1", "oo1"]}


def infer(h):
    h = h.copy()
    for sp_, anc in ANCH.items():
        ia = [names.index(a) for a in anc]
        fa = np.array([tfreq(a) for a in anc])
        za = h[:, ia] / np.array([tpot(a) for a in anc])
        order = np.argsort(fa)
        fa, za = fa[order], za[:, order]
        for m in MINOR[sp_]:
            f = tfreq(m)
            z = np.array([np.interp(f, fa, z_.real) + 1j * np.interp(f, fa, z_.imag) for z_ in za])
            h[:, names.index(m)] = z * tpot(m)
    return h


def ap(h):
    return np.abs(h), np.degrees(-np.angle(h)) % 360


GRIDS = R / "data/NACCS/vdatum_grids"
GRID_ORDER = ("NJncstemb11_8301", "NYNJhbr33_8301", "NJscstemb21_8301", "NJcstemb12_8301", "DEdelbay22_8301",
              "NJVAmab22_8301")


def grid_offsets(plon, plat):
    import rasterio

    off = np.full(len(plon), np.nan)
    src = np.array([""] * len(plon), dtype=object)
    for name in GRID_ORDER:
        with rasterio.open(GRIDS / f"{name}_tss.gtx") as g:
            todo = np.flatnonzero(~np.isfinite(off))
            if not len(todo):
                break
            x = plon[todo] % 360.0
            inb = (g.bounds.left <= x) & (x <= g.bounds.right) & (g.bounds.bottom <= plat[todo]) & (plat[todo] <= g.bounds.top)
            if not inb.any():
                continue
            k = todo[inb]
            v = np.array([s[0] for s in g.sample(zip(x[inb], plat[k]))], dtype="float64")
            ok = v > -80.0
            off[k[ok]] = -v[ok]
            src[k[ok]] = f"grid {name}"
    return off, src


# ---------------------------------------------------------------- 1. the points: nj3r's 246 vs nj2's 244
n3 = xr.open_dataset(NACCS3)
n2 = xr.open_dataset(NACCS2)
st3 = xr.open_dataset(STAGED3, decode_times=False)
b2 = xr.open_dataset(NJ2_B, decode_times=False).load()
e2 = xr.open_dataset(NJ2_EC, decode_times=False).load()
pp = xr.open_dataset(NJ2_PAPER, decode_times=False).load()
P2 = pd.read_csv(POINTS244)
sp3, plon, plat = n3.stations.values, n3.lon.values.astype(float), n3.lat.values.astype(float)
sp2 = n2.stations.values
N = len(sp3)
assert N == 246 == st3.sizes["stations"] and len(sp2) == 244 == b2.sizes["stations"]
px, py = to_utm.transform(plon, plat)
assert np.abs(st3.x.values - px).max() < 0.01 and np.abs(st3.y.values - py).max() < 0.01, "staged order != NACCS nj3r"
assert np.array_equal(P2.sp.values, sp2), "points_244 order != naccs_sandy_nj2"
# nj2's B p000 = the paper's p000 (the latter a netCDF4 copy) and = nj2's EC2015 p000 outside the 29 cut points
assert np.array_equal(b2.zs.values, pp.zs.values) and np.array_equal(b2.time.values, pp.time.values)
for v in ("x", "y", "stations"):
    assert np.array_equal(b2[v].values, e2[v].values) and np.array_equal(b2[v].values, pp[v].values)
arm2 = P2.arm.values
cut2 = np.isin(arm2, ["hell_gate", "hudson"])
assert cut2.sum() == 29
assert np.array_equal(b2.zs.values[:, ~cut2], e2.zs.values[:, ~cut2])
assert (np.abs(b2.zs.values[:, cut2] - e2.zs.values[:, cut2]).max(0) > 0.01).all(), "cut columns are not the NOAA ones"

ix2 = pd.Series(np.arange(244), index=sp2)
shared = np.isin(sp3, sp2)
new = np.flatnonzero(~shared)
k2 = ix2.reindex(sp3).to_numpy()  # nj2 column of each nj3r point (NaN for the new)
sh3 = np.flatnonzero(shared)
sh2 = k2[sh3].astype(int)
assert len(sh3) == 244 and len(new) == 2 and sorted(sp3[new]) == [5475, 11325]
assert np.all(np.diff(sh2) > 0), "shared points not in the same relative order"
dxy = np.hypot(st3.x.values[sh3] - b2.x.values[sh2], st3.y.values[sh3] - b2.y.values[sh2])
assert np.array_equal(st3.x.values[sh3], b2.x.values[sh2]) and np.array_equal(st3.y.values[sh3], b2.y.values[sh2])
assert np.array_equal(plon[sh3], n2.lon.values[sh2]) and np.array_equal(plat[sh3], n2.lat.values[sh2])
print(f"[points] nj3r 246 = nj2's 244 at IDENTICAL x / y (max distance {dxy.max():.3g} m; lon / lat bit-equal, same "
      f"relative order) + new {list(sp3[new])} at nj3r columns {list(new)}")
for c in ("hell_gate", "hudson"):
    a = np.flatnonzero(arm2 == c)
    print(f"[points] cut {c}: nj2 points sp {sorted(sp2[a])[:3]}..(n={len(a)}) all present in nj3r at identical x / y")

# arms for nj3r (the domain's boxes; nearest box when outside all, as make_tide_nj2.py)
arms = [a for a in domain.DOMAINS["nj3r_bed2012"].boundary_arms if a.btype == "waterlevel"]
arm3 = []
for x, y in zip(px, py):
    hit = [a.name for a in arms if bool(a.contains(np.array([x]), np.array([y]))[0])]
    if hit:
        arm3.append(hit[0])
    else:
        dd = [np.hypot(max(a.box[0] - x, 0, x - a.box[2]), max(a.box[1] - y, 0, y - a.box[3])) for a in arms]
        arm3.append(arms[int(np.argmin(dd))].name + "*")
arm3 = np.array(arm3)
assert np.array_equal(np.char.rstrip(arm3[sh3].astype(str), "*"), arm2[sh2]), "an nj2 point changed arm on nj3r"

# chainage along the nj3r forced sea line (projected onto its vertex polyline, UTM)
from shapely.geometry import LineString, Point  # noqa: E402

ln = pd.read_csv(LINE3, comment="#")
lx, ly = to_utm.transform(ln.lon.values.astype(float), ln.lat.values.astype(float))
line = LineString(np.c_[lx, ly])
chain = np.array([line.project(Point(x, y)) for x, y in zip(px, py)]) / 1000
off_line = np.array([line.distance(Point(x, y)) for x, y in zip(px, py)]) / 1000

# ---------------------------------------------------------------- 2. EC2015 + VDatum, the nj2 code path, at all 246
ph, how, km = locate(plon, plat)
ph_inf = infer(ph)
for k in new:
    print(f"[ec2015] sp {sp3[k]}: located '{how[k]}', nearest wet EC2015 node {km[k]:.3f} km")
    if how[k] not in ("element",):
        raise SystemExit(f"STOP: sp {sp3[k]} is '{how[k]}' in EC2015 -- not improvising")
goff, gsrc = grid_offsets(plon, plat)
for k in new:
    if not np.isfinite(goff[k]):
        raise SystemExit(f"STOP: no VDatum grid covers sp {sp3[k]}")
cache = pd.read_csv(VCACHE).set_index("sp_id")
cache3 = pd.read_csv(VCACHE3).set_index("sp_id")
# nj2's rule: the cache for the points shared with v4, the grid for the rest (its 29 cut points)
in_cache = np.isin(sp3, cache.index.values)
offset = np.where(in_cache, cache.reindex(sp3)["offset_navd88_m"].to_numpy(), goff)
assert not in_cache[new].any()
for k in new:
    c3 = cache3.loc[sp3[k], "offset_navd88_m"]
    print(f"[datum] sp {sp3[k]}: VDatum LMSL->NAVD88 {offset[k]:+.5f} m ({gsrc[k]}); NACCS nj3r build's cache "
          f"{c3:+.4f} ({cache3.loc[sp3[k], 'source']}); |diff| {abs(offset[k] - c3):.5f}")
    assert abs(offset[k] - c3) < 6e-5

T0 = pd.Timestamp(b2.time.attrs["units"].split("since ")[1])
tm = T0 + pd.to_timedelta(b2.time.values, unit="min")
assert tm[0] == pd.Timestamp("2012-10-12 00:00") and tm[-1] == pd.Timestamp("2012-11-13 00:00")
assert np.all(np.diff(b2.time.values) == 15.0)
tide = tl.synth(tm, names, *ap(ph_inf))
assert tide.shape == (len(tm), N) and np.isfinite(tide).all()
recon = tide + offset[None, :]
sea_sh3 = sh3[~cut2[sh2]]
sea_sh2 = sh2[~cut2[sh2]]
dz = np.abs(recon[:, sea_sh3] - e2.zs.values[:, sea_sh2]).max()
print(f"[check] code path re-run at the 215 shared sea points vs nj2's EC2015 p000: max |dz| {dz:.2e} m")
assert dz < 1e-9, "the code path does not reproduce nj2's EC2015 file"

# ---------------------------------------------------------------- 3. assemble + write
zs = np.full((len(tm), N), np.nan)
zs[:, sh3] = b2.zs.values[:, sh2]
zs[:, new] = recon[:, new]
assert np.isfinite(zs).all()
minutes = b2.time.values.copy()
NOTE = ("nj3r (Model 3.0) calm tide, offset 0 (NTDE 1983-2001 MSL via VDatum LMSL->NAVD88; no Sa/Ssa). 244 points = "
        "nj2 boundary B p000 columns copied (EC2015 at 215 sea points, NOAA at the 16 Hell Gate + 13 Hudson cut points, "
        "logs/noaa_cuts_2026-11-23/make_tide_noaacuts.py); 2 new points (sp 11325, 5475) = EC2015 (inferred minors) + "
        "VDatum grid, the make_tide_nj2.py code path. logs/nj3r_tide_2026-12-21/make_tide_nj3r.py")
ds = xr.Dataset(
    {"zs": (("time", "stations"), zs, dict(b2.zs.attrs)),
     "spatial_ref": st3.spatial_ref.copy(), "x": ("stations", st3.x.values), "y": ("stations", st3.y.values)},
    coords={"time": ("time", minutes, dict(b2.time.attrs)), "stations": st3.stations.values},
    attrs={"source": NOTE, "offset_m": 0.0, "datum": "NAVD88"},
)
enc = {k: {"dtype": "float64", "_FillValue": np.nan} for k in ("time", "zs", "x", "y")} | {"stations": {"dtype": "int64"}}
OUT.mkdir(exist_ok=True)
if DST.exists():
    with xr.open_dataset(DST, decode_times=False) as old:
        assert np.array_equal(old.zs.values, zs) and np.array_equal(old.x.values, st3.x.values), \
            f"{DST} exists and differs -- refusing to overwrite"
    print(f"[out] {DST.name} exists and matches: kept")
else:
    tmp = DST.with_name("." + DST.name + ".tmp")
    ds.to_netcdf(tmp, encoding=enc)
    tmp.rename(DST)

# ---------------------------------------------------------------- 4. read back + sanity
r = xr.open_dataset(DST, decode_times=False)
assert np.array_equal(r.stations.values, st3.stations.values)
assert np.array_equal(r.x.values, st3.x.values) and np.array_equal(r.y.values, st3.y.values)
assert r.spatial_ref.attrs == st3.spatial_ref.attrs and r.spatial_ref.attrs == b2.spatial_ref.attrs
assert np.array_equal(r.zs.values[:, sh3], b2.zs.values[:, sh2]), "shared columns are not nj2's"
assert np.isfinite(r.zs.values).all()
assert r.time.attrs["units"] == b2.time.attrs["units"] and np.array_equal(r.time.values, b2.time.values)
assert set(r.variables) == set(b2.variables) and r.zs.dims == b2.zs.dims
print(f"[out] {DST}  md5 {md5(DST)}  {DST.stat().st_size / 1e6:.2f} MB")
print(f"[out] time {tm[0]} .. {tm[-1]}, {len(tm)} steps of 15 min; zs {float(r.zs.min()):+.3f} .. "
      f"{float(r.zs.max()):+.3f} m; no NaN")
win = tm >= pd.Timestamp("2012-10-14 12:00")
mean_all = float(r.zs.values[win].mean())
print(f"[out] mean zs (10-14 12:00 .. 11-13) over 246 points {mean_all:+.4f} m; mean VDatum offset {offset.mean():+.4f} "
      f"(nj2 244: {P2.offset.mean():+.4f}); level_m for the arm = round(0 + mean offset, 3) = {round(offset.mean(), 3)}")

# least-squares M2 / S2 / N2 / K1 / O1 / M4 + mean on the WRITTEN series (independent of the constants)
FIT = ["m2", "s2", "n2", "k1", "o1", "m4"]
th_h = ((tm - tm[0]) / pd.Timedelta(hours=1)).to_numpy(float)[win]
om = {c: tfreq(c) * 3600.0 for c in FIT}  # rad / h
A = np.column_stack([np.ones(win.sum())] + [f(om[c] * th_h) for c in FIT for f in (np.cos, np.sin)])
coef, *_ = np.linalg.lstsq(A, r.zs.values[win], rcond=None)
res = {"mean": coef[0]}
for j, c in enumerate(FIT):
    a_, b_ = coef[1 + 2 * j], coef[2 + 2 * j]
    res[f"{c}_amp"] = np.hypot(a_, b_)
    res[f"{c}_lag"] = np.degrees(np.arctan2(b_, a_)) % 360  # lag on the window's own clock: for NEIGHBOUR comparison
tab = pd.DataFrame(dict(index=np.arange(N), sp=sp3, arm=arm3, lon=plon, lat=plat, x=px, y=py,
                        chain_km=chain.round(3), off_line_km=off_line.round(3), new=~shared,
                        nj2_index=np.where(shared, k2, -1).astype(int), how=how, km_wet=km.round(3),
                        M2_A=np.abs(ph_inf[:, im2]).round(4), M2_G=(np.degrees(-np.angle(ph_inf[:, im2])) % 360).round(2),
                        offset=offset.round(5), offset_src=np.where(in_cache, "cache (grid)", gsrc),
                        **{k: np.round(v, 4) for k, v in res.items()}))
tab.to_csv(HERE / "points_246.csv", index=False)

# neighbours of the 2 new points: along the sea line (chainage) among points within 3 km of the line
on_line = off_line < 3.0
rows = []
for k in new:
    cand = np.flatnonzero(on_line & shared)
    order = cand[np.argsort(np.abs(chain[cand] - chain[k]))]
    before = [j for j in order if chain[j] <= chain[k]][:2]
    after = [j for j in order if chain[j] > chain[k]][:2]
    for j in sorted(before + after, key=lambda j: chain[j]) + [k]:
        rows.append(dict(new_sp=sp3[k], sp=sp3[j], role="NEW" if j == k else ("before" if chain[j] <= chain[k] else "after"),
                         arm=arm3[j], chain_km=chain[j], dist_km=np.hypot(px[j] - px[k], py[j] - py[k]) / 1000,
                         M2_A_const=abs(ph_inf[j, im2]), M2_G_const=np.degrees(-np.angle(ph_inf[j, im2])) % 360,
                         M2_A_fit=res["m2_amp"][j], M2_lag_fit=res["m2_lag"][j], K1_A_fit=res["k1_amp"][j],
                         mean_fit=res["mean"][j], offset=offset[j]))
nb = pd.DataFrame(rows)
nb.round(4).to_csv(HERE / "new_point_neighbours.csv", index=False)
pd.set_option("display.width", 220, "display.max_columns", 30)
print("\n[neighbours] the two new points among their along-line neighbours (const = EC2015 constants; fit = LS on the "
      "written series, window 10-14 12:00 .. 11-13)")
print(nb.round(4).to_string(index=False))
for k in new:
    g = nb[nb.new_sp == sp3[k]]
    nbr = g[g.role != "NEW"]
    me = g[g.role == "NEW"].iloc[0]
    flags = []
    for col in ("M2_A_fit", "M2_lag_fit", "mean_fit"):
        lo_, hi_ = nbr[col].min(), nbr[col].max()
        flags.append(f"{col} {me[col]:.4f} in [{lo_:.4f}, {hi_:.4f}]: {'YES' if lo_ - 1e-3 <= me[col] <= hi_ + 1e-3 else 'NO'}")
    print(f"[neighbours] sp {sp3[k]}: " + "; ".join(flags))

# a continuity scan along the line: the largest M2 jump between consecutive on-line points
o = np.flatnonzero(on_line)
o = o[np.argsort(chain[o])]
dA = np.abs(np.diff(res["m2_amp"][o]))
dG = np.abs(((np.diff(res["m2_lag"][o]) + 180) % 360) - 180)
print(f"\n[continuity] {len(o)} points within 3 km of the sea line: consecutive M2 |dA| p50 {np.median(dA) * 1000:.1f} mm, "
      f"max {dA.max() * 1000:.1f} mm (sp {sp3[o][np.argmax(dA)]}->{sp3[o][np.argmax(dA) + 1]}); |dG| p50 {np.median(dG):.2f} deg, "
      f"max {dG.max():.2f} deg (sp {sp3[o][np.argmax(dG)]}->{sp3[o][np.argmax(dG) + 1]})")
for k in new:
    i = int(np.flatnonzero(o == k)[0])
    s = slice(max(i - 1, 0), i + 2)
    print(f"[continuity] around sp {sp3[k]}: consecutive M2 |dA| {np.round(np.abs(np.diff(res['m2_amp'][o][s])) * 1000, 1)} mm, "
          f"|dG| {np.round(np.abs(((np.diff(res['m2_lag'][o][s]) + 180) % 360) - 180), 2)} deg")
by_arm = tab.assign(arm=np.char.rstrip(arm3.astype(str), "*")).groupby("arm").agg(
    n=("sp", "size"), new=("new", "sum"), m2_amp_min=("m2_amp", "min"), m2_amp_max=("m2_amp", "max"),
    mean_min=("mean", "min"), mean_max=("mean", "max"))
print("\n" + by_arm.round(4).to_string())
json.dump(dict(file=str(DST), md5=md5(DST), n_points=N, new_sp=[int(sp3[k]) for k in new], new_index=[int(k) for k in new],
               shared_from=str(NJ2_B), shared_from_md5=md5(NJ2_B), ec2015=str(EC), reproduce_max_dz=float(dz),
               mean_offset=float(offset.mean()), level_m=round(float(offset.mean()), 3),
               time=[str(tm[0]), str(tm[-1])], steps=len(tm), dt_min=15),
          open(HERE / "make_tide_nj3r.json", "w"), indent=1)
print("done")
