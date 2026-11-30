"""Head-of-tide variants of the v4 ring (user, 2026-10-02: build A and A+ on v4's mesh).

    NJ_DOMAIN=v4 python logs/v4_hot_2026-10-02/splice_ring.py

A  = `v4_hot`      : every river arm trimmed at its head-of-tide line (the 09-25 lines,
                     `logs/river_memo_2026-10-02/crossings_09-24_head_of_tide.geojson`);
                     Raritan at Bound Brook, Maurice at the Union Lake dam (user 10-02).
A+ = `v4_hot_plus` : the same, but the Cohansey and Neshaminy keep v4's +3 m reaches (the
                     soft tidal limits, where v4's +3 m run rises 2.2-2.4 m above the line).

A mechanical splice into the HAND-EDITED ring, not a generated ring: on each trimmed arm
the vertices between the two places the head-of-tide line meets the ring are replaced by
two named vertices at those points (`hot_<river>_1/_2`). Every other vertex is v4's,
verbatim. Check the output with `scripts/audit_region_v4.py --ring <csv>` and the figure.

Also writes, per trimmed river, the inflow point(s) moved onto the new line: where the
river's own +3 m-run channel (river_pieces.py upstream mask) touches the line, then the
nearest wet v4 face on the bay side. And the wall box (line extent + 150 m) for domain.py.
"""

# ruff: noqa: I001
import json
from pathlib import Path

import pyproj  # noqa: F401
import geopandas as gpd
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import xarray as xr
from rasterio.features import rasterize
from rasterio.transform import Affine
from scipy import ndimage
from shapely.geometry import LineString, Point, Polygon

HERE = Path(__file__).parent
MEMO = Path("logs/river_memo_2026-10-02")
CRS = 32618
SOFT = {"cohansey_bridgeton", "neshaminy"}  # kept at v4's reach in A+
# Left at v4's cut (nothing to gain): Brandywine (v4 already cuts there), Passaic (v4 cuts at
# Dundee too; 19 faces above), Rahway (its line lies INSIDE the ring, 1.5 km east of the
# edge: trimming it would remove a Linden/Woodbridge strip, not a river arm; 36 faces).
SKIP = {"brandywine_wilmington", "passaic_dundee", "rahway_dam"}
RIVERS = {"delaware_trenton": ["Delaware"],
          "raritan_bound_brook": ["Raritan", "Millstone", "Middle Brook (W Br)"],
          "rahway_dam": ["Rahway"], "schuylkill_fairmount": ["Schuylkill"],
          "christina_white_clay": ["Christina", "White Clay Creek"], "neshaminy": ["Neshaminy"],
          "cohansey_bridgeton": ["Cohansey"], "maurice_millville": ["Maurice"],
          "passaic_dundee": ["Passaic"], "hackensack_new_milford": ["Hackensack", "Pascack Brook"]}

# Hand edits (2026-10-02, from hand_edit_map.png) where a head-of-tide line's end lands
# INSIDE the ring instead of on an arm edge: (v4 vertices removed, new vertices in ring
# order). Intersections with v4 edges computed by hand from the vertices named.
MANUAL = {
    # pa_delco_05 -> [Fairmount line, W end on the pa_delco_05-schuylkill_01 edge] ->
    # schuylkill_04: the new east leg runs N over dry North Philadelphia ground.
    "schuylkill_fairmount": (["schuylkill_01", "schuylkill_02", "schuylkill_03"],
                             [("hot_schuylkill_fairmount_1", -75.22062, 39.972),
                              ("hot_schuylkill_fairmount_2", -75.168, 39.972)]),
    # de_cd_09 -> the bent 09-25 line (crosses the Christina, then White Clay) -> its N leg
    # meets the wilmington_01-02 edge at lon -75.662.
    "christina_white_clay": (["wilmington_01"],
                             [("hot_christina_white_clay_1", -75.672, 39.638),
                              ("hot_christina_white_clay_2", -75.69, 39.655),
                              ("hot_christina_white_clay_3", -75.662, 39.688),
                              ("hot_christina_white_clay_4", -75.662, 39.71942)]),
    # W end on the pa_bucks_01-02 edge; the E end goes on to pa_bucks_03.
    "neshaminy": (["pa_bucks_02"],
                  [("hot_neshaminy_1", -74.93317, 40.112), ("hot_neshaminy_2", -74.88, 40.112)]),
    # nj_cumberland_01 -> the Bridgeton line -> its E end on the nj_cumberland_02-03 edge.
    "cohansey_bridgeton": (["nj_cumberland_02"],
                           [("hot_cohansey_bridgeton_1", -75.255, 39.44),
                            ("hot_cohansey_bridgeton_2", -75.21556, 39.44)]),
}

to_utm = pyproj.Transformer.from_crs(4326, CRS, always_xy=True).transform
to_ll = pyproj.Transformer.from_crs(CRS, 4326, always_xy=True).transform

src_csv = Path("data/v4_design/region_v4_vertices.csv")
header = [ln for ln in src_csv.read_text().splitlines() if ln.startswith("#")]
ring = pd.read_csv(src_csv, comment="#")
ring["x"], ring["y"] = to_utm(ring.lon.values, ring.lat.values)

hot = json.load(open(MEMO / "crossings_09-24_head_of_tide.geojson"))
lines = {f["properties"]["name"]: gpd.GeoSeries.from_wkt([f["properties"]["drawn_line"]], crs=4326)
         .to_crs(CRS).iloc[0] for f in hot["features"] if f["properties"]["name"] in RIVERS}
dis = xr.open_dataset("data/discharge_v4/usgs_sandy_discharge_v4.nc")
rt = pd.read_csv("logs/v4_design_2026-09-28/river_table/river_table.csv")
site_of = dict(zip(rt.river, rt.site))
sx, sy = to_utm(dis.lon.values, dis.lat.values)
src_xy = {int(i): (x, y) for i, x, y in zip(dis["index"].values, sx, sy)}


def ext(ln: LineString, d=3000.0) -> LineString:
    c = np.asarray(ln.coords)
    a = c[0] + (c[0] - c[1]) / np.linalg.norm(c[0] - c[1]) * d
    b = c[-1] + (c[-1] - c[-2]) / np.linalg.norm(c[-1] - c[-2]) * d
    return LineString([tuple(a), *map(tuple, c), tuple(b)])


def splice(df: pd.DataFrame, name: str, ln: LineString, pts) -> tuple[pd.DataFrame, LineString]:
    """Replace the arm of `df` cut off by `ln` (the side holding `pts`) with 2 vertices."""
    P = np.c_[df.x.values, df.y.values]
    n = len(P)
    el = ext(ln)
    hits = []  # (distance along el, edge index i (P[i] -> P[i+1]), point)
    for i in range(n):
        seg = LineString([P[i], P[(i + 1) % n]])
        x = seg.intersection(el)
        if x.is_empty:
            continue
        for g in getattr(x, "geoms", [x]):
            hits.append((el.project(g), i, (g.x, g.y)))
    hits.sort()
    best = None
    for (t0, i, p0), (t1, j, p1) in zip(hits, hits[1:]):
        if i == j:
            continue
        a, b = (i, j) if i < j else (j, i)
        pa, pb = (p0, p1) if i < j else (p1, p0)
        inner = [pa, *map(tuple, P[a + 1:b + 1]), pb]  # the ring between the two hits
        if len(inner) < 3:
            continue
        arm = Polygon(inner)
        if not arm.is_valid:
            arm = arm.buffer(0)
        keep_inner = all(arm.contains(Point(q)) for q in pts)
        outer = Polygon([pb, *map(tuple, P[b + 1:]), *map(tuple, P[:a + 1]), pa])
        if not outer.is_valid:
            outer = outer.buffer(0)
        keep_outer = all(outer.contains(Point(q)) for q in pts)
        for side, poly, ok in (("inner", arm, keep_inner), ("outer", outer, keep_outer)):
            if ok and (best is None or poly.area < best[0]):
                best = (poly.area, side, a, b, pa, pb)
    if best is None:
        FAILED.append(name)
        print(f"  {name:24s} NOT SPLICED — the line does not cut a closed arm; needs a hand edit")
        return df, None
    area, side, a, b, pa, pb = best
    lo1, la1 = to_ll(*pa)
    lo2, la2 = to_ll(*pb)
    note = f"head-of-tide line {name} (09-25), spliced 2026-10-02"
    v1 = dict(name=f"hot_{name}_1", lon=round(lo1, 5), lat=round(la1, 5), note=note, x=pa[0], y=pa[1])
    v2 = dict(name=f"hot_{name}_2", lon=round(lo2, 5), lat=round(la2, 5), note=note, x=pb[0], y=pb[1])
    if side == "inner":  # drop P[a+1..b], keep the rest
        removed = df.name.values[a + 1:b + 1]
        new = pd.concat([df.iloc[:a + 1], pd.DataFrame([v1, v2]), df.iloc[b + 1:]], ignore_index=True)
    else:  # the arm wraps past the file start: keep P[a+1..b]
        removed = np.r_[df.name.values[b + 1:], df.name.values[:a + 1]]
        new = pd.concat([pd.DataFrame([v2]), df.iloc[a + 1:b + 1], pd.DataFrame([v1])], ignore_index=True)
    ARMS[name] = Polygon(inner) if side == "inner" else None
    if side != "inner":
        ARMS[name] = Polygon(np.c_[df.x, df.y]).difference(
            Polygon([pb, *map(tuple, P[b + 1:]), *map(tuple, P[:a + 1]), pa]))
    print(f"  {name:24s} removed {len(removed):2d} vertices ({', '.join(removed[:6])}{' …' if len(removed) > 6 else ''}); "
          f"arm {area / 1e6:6.1f} km²; new line {LineString([pa, pb]).length / 1e3:.2f} km")
    return new, LineString([pa, pb])


# --- inflow points onto the new line ------------------------------------------------
z = np.load(MEMO / "upstream_masks.npz")
T = Affine(*z["T"])
H, W = z["shape"]
m = xr.open_dataset("experiments/v4/naccs-nowaves+rain-off+slr-3m/sfincs_map.nc")
fn = m.mesh2d_face_nodes.values
valid = np.isfinite(fn) & (np.nan_to_num(fn, nan=-1) >= 0)
st = int(m.mesh2d_face_nodes.attrs.get("start_index", 0))
idx = np.where(valid, np.nan_to_num(fn) - st, 0).astype(np.int64)
cx = np.where(valid, m.mesh2d_node_x.values[idx], 0).sum(1) / valid.sum(1)
cy = np.where(valid, m.mesh2d_node_y.values[idx], 0).sum(1) / valid.sum(1)
zb = m.zb.values
zmax = np.nanmax(m.zsmax.values, 0)
wetf = (m.msk.values > 0) & np.isfinite(zb) & np.isfinite(zmax) & (zmax - zb > 0.15)


def rc(x, y):
    c, r = ~T * (x, y)
    return int(r), int(c)


def inflow_face(name, seg: LineString, gx, gy, poly: Polygon):
    """This source's own upstream channel (the river_pieces upstream mask component nearest
    the old inflow) -> where it touches the new edge -> the LOWEST-bed wet face of the +3 m
    run inside the new ring within 300 m of the edge and 600 m of that contact."""
    up = z[f"+3 m|{name}"] | z[f"Sandy|{name}"]
    lab, nlab = ndimage.label(up)
    r, c = rc(gx, gy)
    ids = set()
    for rad in (4, 20, 80):
        win = lab[max(r - rad, 0):r + rad + 1, max(c - rad, 0):c + rad + 1]
        ids = set(np.unique(win)) - {0}
        if ids:
            break
    comp = np.isin(lab, list(ids)) if ids else up
    wall = rasterize([(seg.buffer(60), 1)], out_shape=(H, W), transform=T, fill=0, dtype="uint8").astype(bool)
    touch = ndimage.binary_dilation(comp, iterations=4) & wall
    if not touch.any():  # the upstream water does not reach the edge (Oradell): use the
        touch = wall     # deepest wet cell along the whole edge (one channel crosses it)
    rr, cc = np.nonzero(touch)
    tx, ty = T * (cc + 0.5, rr + 0.5)
    tp = np.c_[tx, ty][:: max(1, len(tx) // 200)]
    near_seg = np.array([seg.distance(Point(x, y)) for x, y in zip(cx, cy)]) if False else None
    box = (cx > seg.bounds[0] - 700) & (cx < seg.bounds[2] + 700) & (cy > seg.bounds[1] - 700) & (cy < seg.bounds[3] + 700)
    cand = np.where(wetf & box)[0]
    cand = cand[[seg.distance(Point(cx[i], cy[i])) < 300 and poly.contains(Point(cx[i], cy[i])) for i in cand]]
    if len(cand) == 0:
        return None, (float(tx.mean()), float(ty.mean()))
    dmin = np.min(np.hypot(cx[cand][:, None] - tp[None, :, 0], cy[cand][:, None] - tp[None, :, 1]), 1)
    cand = cand[dmin < 600]
    if len(cand) == 0:
        return None, (float(tx.mean()), float(ty.mean()))
    return int(cand[np.argmin(zb[cand])]), None


out = {}
ARMS = {}
FAILED = []
for variant, rivers in (("v4_hot", [r for r in RIVERS if r not in SKIP]),
                        ("v4_hot_plus", [r for r in RIVERS if r not in SKIP | SOFT])):
    print(f"\n== {variant}")
    df = ring.copy()
    segs = {}
    for r in rivers:
        pts = [src_xy[int(site_of[s])] for s in RIVERS[r]]
        if r in MANUAL:
            gone, add = MANUAL[r]
            i0 = int(np.where(df.name.values == gone[0])[0][0])
            assert list(df.name.values[i0:i0 + len(gone)]) == gone, (r, gone)
            nx_, ny_ = to_utm([a[1] for a in add], [a[2] for a in add])
            rows_ = [dict(name=a[0], lon=a[1], lat=a[2],
                          note=f"head-of-tide line {r} (09-25), hand edit 2026-10-02", x=x, y=y)
                     for a, x, y in zip(add, nx_, ny_)]
            before = Polygon(np.c_[df.x, df.y])
            df = pd.concat([df.iloc[:i0], pd.DataFrame(rows_), df.iloc[i0 + len(gone):]], ignore_index=True)
            seg = LineString(list(zip(nx_, ny_)))
            ARMS[r] = before.difference(Polygon(np.c_[df.x, df.y]))
            print(f"  {r:24s} HAND EDIT: removed {gone}; arm {ARMS[r].area / 1e6:6.1f} km²; "
                  f"new edge {seg.length / 1e3:.2f} km")
        else:
            df, seg = splice(df, r, lines[r], pts)
        if seg is not None:
            segs[r] = seg
    poly = Polygon(np.c_[df.x, df.y])
    print(f"  ring valid {poly.is_valid}, {len(ring)} -> {len(df)} vertices, "
          f"area {Polygon(np.c_[ring.x, ring.y]).area / 1e6:,.0f} -> {poly.area / 1e6:,.0f} km²")
    dst = Path(f"data/v4_design/region_{variant}_vertices.csv")
    head = header + [
        f"# {variant.upper()} (2026-10-02, user: build A and A+ on v4's frozen mesh): v4's ring with "
        + ("every river arm" if variant == "v4_hot" else "every river arm EXCEPT the Cohansey and Neshaminy")
        + " trimmed at today's head of tide",
        "# (the 09-25 lines; Raritan at Bound Brook, Maurice at the Union Lake dam). Spliced by "
        "logs/v4_hot_2026-10-02/splice_ring.py: hot_<river>_1/_2 replace the arm; all other vertices are v4's.",
    ]
    dst.write_text("\n".join(head) + "\n" + df[["name", "lon", "lat", "note"]].to_csv(index=False))
    rows = []
    for r, seg in segs.items():
        bx = [round(v, -2) for v in seg.buffer(150).bounds]
        for s in RIVERS[r]:
            site = int(site_of[s])
            gx, gy = src_xy[site]
            f, _ = inflow_face(r, seg, gx, gy, poly)
            lo, la = to_ll(cx[f], cy[f]) if f is not None else (np.nan, np.nan)
            rows.append(dict(cut=r, river=s, site=site, old_lon=dis.lon.sel(index=site).item(),
                             old_lat=dis.lat.sel(index=site).item(), new_lon=round(lo, 5),
                             new_lat=round(la, 5), face=f, zb=None if f is None else round(float(zb[f]), 2),
                             moved_km=round(np.hypot(cx[f] - gx, cy[f] - gy) / 1e3, 2) if f is not None else None,
                             box=tuple(int(v) for v in bx)))
    tab = pd.DataFrame(rows)
    print(tab.drop(columns=["old_lon", "old_lat"]).to_string(index=False))
    tab.to_csv(HERE / f"inflows_{variant}.csv", index=False)
    out[variant] = (df, segs, tab)

if FAILED:
    for r in sorted(set(FAILED)):
        c = np.asarray(lines[r].coords)
        lo, la = to_ll(c[:, 0], c[:, 1])
        near = ring[(abs(ring.lon - lo.mean()) < 0.08) & (abs(ring.lat - la.mean()) < 0.08)]
        print(f"\n{r}: line {list(zip(np.round(lo, 4), np.round(la, 4)))}; inflows "
              f"{[(s, round(dis.lon.sel(index=int(site_of[s])).item(), 4), round(dis.lat.sel(index=int(site_of[s])).item(), 4)) for s in RIVERS[r]]}")
        print(near[["name", "lon", "lat"]].to_string())
    raise SystemExit("hand edits needed for: " + ", ".join(sorted(set(FAILED))))

# --- what each removed arm holds (nothing should be dropped by accident)
_ms = xr.open_dataset("experiments/v4/naccs-nowaves/sfincs_map.nc")
wet_sandy = (m.msk.values > 0) & ((np.nanmax(_ms.zsmax.values, 0) - zb) > 0.15)
_X = np.where(valid, m.mesh2d_node_x.values[idx], np.nan)
_Y = np.where(valid, m.mesh2d_node_y.values[idx], np.nan)
area_f = (np.nanmax(_X, 1) - np.nanmin(_X, 1)) * (np.nanmax(_Y, 1) - np.nanmin(_Y, 1))
import rasterio  # noqa: E402
from nj_sfincs import domain  # noqa: E402

dom = domain.active()
hw = gpd.read_file(dom.hwm_geojson).to_crs(CRS)
ga = gpd.GeoDataFrame({"name": [g.name for g in dom.obs_gauges]},
                      geometry=gpd.points_from_xy([g.lon for g in dom.obs_gauges],
                                                  [g.lat for g in dom.obs_gauges]), crs=4326).to_crs(CRS)
srcs = gpd.GeoDataFrame({"site": dis["index"].values}, geometry=gpd.points_from_xy(sx, sy), crs=CRS)
name_of = {int(v): k for k, v in site_of.items()}
with rasterio.open(dom.motf_tif) as mo_, rasterio.open(dom.motf_valid_tif) as mv_:
    from rasterio.mask import mask as rmask
    print("\nremoved arms (v4_hot): what they hold")
    for r, arm in ARMS.items():
        a_ = gpd.GeoSeries([arm], crs=CRS).to_crs(mo_.crs).iloc[0]
        mo, _ = rmask(mo_, [a_], crop=True, filled=True, nodata=0)
        mv, tr = rmask(mv_, [a_], crop=True, filled=True, nodata=0)
        px = abs(tr.a * tr.e) / 1e6
        own = {int(site_of[x]) for x in RIVERS[r]}
        inside = set(srcs[srcs.within(arm)].site.astype(int))
        fa = (cx > arm.bounds[0]) & (cx < arm.bounds[2]) & (cy > arm.bounds[1]) & (cy < arm.bounds[3])
        fi = np.where(fa)[0]
        fi = fi[[arm.contains(Point(cx[i], cy[i])) for i in fi]]
        sw = fi[wet_sandy[fi] & (zb[fi] > 0)]
        print(f"  {r:24s} faces {len(fi):6d}  Sandy-run wet land {sw.size:5d} faces (~{area_f[sw].sum() / 1e6:4.2f} km²)")
        print(f"  {r:24s} {arm.area / 1e6:6.1f} km²  MOTF {((mo > 0) & (mv > 0)).sum() * px:5.2f} km² "
              f"(NJ-valid {(mv > 0).sum() * px:5.1f})  HWMs {list(hw[hw.within(arm)].hwm_id)}  "
              f"gauges {list(ga[ga.within(arm)].name)}  other inflows {[name_of.get(i, i) for i in inside - own]}")

# --- check figure: per trimmed river, v4 ring (grey), new ring (blue), line, old/new inflow
names = [r for r in RIVERS if r not in SKIP]
fig, axs = plt.subplots(3, 4, figsize=(20, 15))
v4poly = Polygon(np.c_[ring.x, ring.y])
for ax, r in zip(axs.flat, names):
    v = "v4_hot"
    df, segs, tab = out[v]
    seg = segs[r]
    cxm, cym = seg.centroid.x, seg.centroid.y
    for poly_, col, lw in ((v4poly, "0.6", 3), (Polygon(np.c_[df.x, df.y]), "tab:blue", 1.5)):
        ax.plot(*poly_.exterior.xy, color=col, lw=lw)
    if r in SOFT:
        ax.plot(*Polygon(np.c_[out["v4_hot_plus"][0].x, out["v4_hot_plus"][0].y]).exterior.xy, "--", color="tab:green", lw=1.2)
    ax.plot(*lines[r].xy, "k:", lw=1)
    ax.plot(*seg.xy, "r-", lw=2)
    t = tab[tab.cut == r]
    ox, oy = to_utm(t.old_lon.values, t.old_lat.values)
    nx_, ny_ = to_utm(t.new_lon.values, t.new_lat.values)
    ax.plot(ox, oy, "o", mfc="none", mec="k", ms=8)
    ax.plot(nx_, ny_, "*", color="tab:orange", ms=12)
    b = 9000
    ax.set_xlim(cxm - b, cxm + b)
    ax.set_ylim(cym - b, cym + b)
    ax.set_aspect(1)
    ax.set_xticks([])
    ax.set_yticks([])
    ax.set_title(f"{r}" + ("  (A+ keeps v4's reach, green dashed)" if r in SOFT else ""), fontsize=9)
for ax in axs.flat[len(names):]:
    ax.axis("off")
fig.suptitle("grey = v4 ring; blue = v4_hot ring; red = the new cut; dotted = head-of-tide line; "
             "o = v4 inflow; * = moved inflow")
fig.tight_layout()
fig.savefig(HERE / "splice_check.png", dpi=75)
