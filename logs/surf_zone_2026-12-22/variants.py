"""Why the 25 m band near the forced line is streaky, and two smoother versions (2026-12-22).

Reads the frozen nj3r mesh and the gate bed; writes variants.txt / variants.png here. ~1 min, no job.
  asis   the 3.0 rule: 25 m where bed is -8..+3 m, within 6 km of the forced line
  shore  25 m landward of the SMOOTHED -8 m contour (Gaussian, sigma 400 m, as the wavemaker line), whatever the depth
         of small troughs inside; only the part joined to the shore; within 6 km of the forced line
  ocean  = shore, but 6 km from the OCEAN arm only (Cape May -> Sandy Hook), not from the Delaware mouth or Lower Bay
"""
import sys
from pathlib import Path

import nj_sfincs  # noqa: F401
import geopandas as gpd
import matplotlib as mpl
import numpy as np
import rasterio
from rasterio.features import rasterize
from scipy import ndimage as nd
from shapely.geometry import LineString

mpl.use("Agg")
import matplotlib.pyplot as plt

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from plot_mesh_resolution import MESHES, Mesh

BED = "/scratch/tpj8/nj_bight_sfincs_data/bed_rules_nj3r/bed25/bed25_min_lower.tif"
out = open(HERE / "variants.txt", "w")


def say(*a):
    print(*a)
    print(*a, file=out)


rows = [r.split(",") for r in open(ROOT / "data/nj3r_design/waterlevel_line_nj3r.csv") if not r.startswith("#")]
pts = [(r[0], float(r[1]), float(r[2])) for r in rows if r[1][:1] == "-"]
g = gpd.GeoSeries(gpd.points_from_xy([p[1] for p in pts], [p[2] for p in pts]), crs=4326).to_crs(32618)
line = LineString([(p.x, p.y) for p in g])
oc = [(p.x, p.y) for p, q in zip(g, pts, strict=True) if 38.88 < q[2] < 40.47 and q[1] > -74.95]
ocean = LineString(oc)
say("forced line vertices", len(pts), "ocean part", len(oc), f"{ocean.length / 1e3:.0f} km")
x0, y0, x1, y1 = line.buffer(9000).bounds
with rasterio.open(BED) as s:
    w = rasterio.windows.from_bounds(x0, y0, x1, y1, s.transform).round_offsets().round_lengths()
    w = w.intersection(rasterio.windows.Window(0, 0, s.width, s.height))
    z, T, nod = s.read(1, window=w).astype("f4"), s.window_transform(w), s.nodata
ok = np.isfinite(z) & (z != nod) & (np.abs(z) < 500)
H, W = z.shape
say("bed window", z.shape, "valid", round(ok.mean(), 3))
xs, ys = T.c + 25 * (np.arange(W) + 0.5), T.f - 25 * (np.arange(H) + 0.5)
CACHE = Path("/scratch/tpj8/surf_zone_lev.npy")  # the mesh level per 25 m pixel, delete to rebuild
if CACHE.exists():
    lev = np.load(CACHE)
else:
    lev = Mesh(MESHES["Model 3.0"]).sample(*np.meshgrid(xs.astype("f4"), ys))
    np.save(CACHE, lev)
act = lev > 0


def near(geom):
    return rasterize([(geom.buffer(6000), 1)], (H, W), transform=T, dtype="uint8").astype(bool) & act


N, NO = near(line), near(ocean)
sm = nd.gaussian_filter(np.where(ok, z, 0), 16) / np.maximum(nd.gaussian_filter(ok.astype("f4"), 16), 1e-3)
S8 = np.ones((3, 3), bool)


def joined(m):
    """Keep the pieces that reach normally dry ground (bed above +0.5 m)."""
    lab, n = nd.label(m, S8)
    keep = np.zeros(n + 1, bool)
    keep[np.unique(lab[m & (z > 0.5)])] = True
    keep[0] = False
    return keep[lab]


V = {
    "asis": N & ok & (z >= -8) & (z <= 3),
    "shore": N & ok & joined(N & (sm >= -8)) & (z <= 3),
}
V["ocean"] = NO & ok & joined(NO & (sm >= -8)) & (z <= 3)
wet = ok & (z < -1) & N  # water, bed deeper than 1 m
say(f"\nmesh at 25 m within 6 km of the line, in water deeper than 1 m: {((lev == 4) & wet).sum() * 625 / 1e6:.0f} km2")
g25 = lev >= 4
say(f"agreement of the real 25 m cells with asis in that water: {(g25 & V['asis'] & wet).sum() / (V['asis'] & wet).sum():.3f} of asis is 25 m;"
    f" {(g25 & wet & ~V['asis']).sum() * 625 / 1e6:.0f} km2 of 25 m is not asis (other rules, cell edges)")
for k, m in V.items():
    mw = m & wet
    lab, n = nd.label(m, S8)
    sz = np.bincount(lab.ravel())[1:]
    hasdry = np.zeros(n + 1, bool)
    hasdry[np.unique(lab[m & (z > 0.5)])] = True
    det = ~hasdry[1:]
    edge = ((m[:, 1:] != m[:, :-1]) & wet[:, 1:] & wet[:, :-1]).sum() + ((m[1:] != m[:-1]) & wet[1:] & wet[:-1]).sum()
    d = V["asis"] & ~m
    a = m & ~V["asis"]
    say(f"{k:6s} total {m.sum() * 625 / 1e6:7.1f} km2 | in water {mw.sum() * 625 / 1e6:6.1f} km2 | detached patches {det.sum():4d}"
        f" = {sz[det].sum() * 625 / 1e6:5.1f} km2 | 25/50 m edge in water {edge * 25 / 1e3:6.0f} km"
        f" | drops {d.sum() * 625 / 1e6:.1f} adds {a.sum() * 625 / 1e6:.1f} km2 -> cells {(m.sum() - V['asis'].sum()):+,d}")
# time step ~ dx / sqrt(g h): the added troughs against today's most limiting cells in this window (pixel depth + 2 m of tide)
for k in ("shore", "ocean"):
    h = -z[V[k] & ~V["asis"] & wet]
    say(f"{k}: depth of the ground it adds, m: p50 {np.median(h):.1f} p99 {np.percentile(h, 99):.1f} max {h.max():.1f};"
        f" min dx/sqrt(gh) {25 / np.sqrt(9.81 * (h.max() + 2)):.2f} s; km2 deeper than 12 / 18 m: {(h > 12).sum() * 625 / 1e6:.2f} / {(h > 18).sum() * 625 / 1e6:.2f}")
for v in (3, 4, 5):
    h = -z[(lev == v) & ok & (z < -1)]
    say(f"today {200 / 2 ** (v - 1):g} m cells: deepest {h.max():.1f} m, p99.9 {np.percentile(h, 99.9):.1f} -> min dx/sqrt(gh) {200 / 2 ** (v - 1) / np.sqrt(9.81 * (h.max() + 2)):.2f} s")
boxes = {"Delaware Bay mouth": (483e3, 524e3, 4288e3, 4318e3), "Atlantic City - Little Egg": (535e3, 568e3, 4345e3, 4380e3),
         "Lower Bay entrance": (573e3, 597e3, 4472e3, 4497e3)}
fig, ax = plt.subplots(3, 4, figsize=(14, 11.5), layout="constrained")
cm = mpl.colors.ListedColormap(plt.get_cmap("viridis_r")(np.linspace(0.04, 1, 5)))
for r, (name, b) in enumerate(boxes.items()):
    i = slice(int((T.f - b[3]) // 25), int((T.f - b[2]) // 25))
    j = slice(max(int((b[0] - T.c) // 25), 0), int((b[1] - T.c) // 25))
    ext = (xs[j][0], xs[j][-1], ys[i][-1], ys[i][0])
    zc, lc, wc = z[i, j], lev[i, j], wet[i, j]
    im = ax[r, 0].imshow(np.where(lc > 0, zc, np.nan), extent=ext, cmap="Blues_r", vmin=-20, vmax=0)
    ax[r, 0].contour(xs[j], ys[i], np.where(ok[i, j], zc, np.nan), [-8], colors="crimson", linewidths=0.6)
    for c, (k, t) in enumerate((("asis", "3.0 now"), ("shore", "Smoothed, joined to shore"), ("ocean", "Same, ocean coast only")), 1):
        q = np.where(V[k][i, j] & wc, 4, np.where(wc, 3, lc))
        ax[r, c].imshow(np.ma.masked_equal(q, 0), extent=ext, cmap=cm, vmin=0.5, vmax=5.5, interpolation="nearest")
        ax[0, c].set_title(t)
    ax[r, 0].set_ylabel(name)
    for a in ax[r]:
        a.set(xlim=b[:2], ylim=b[2:], xticks=[], yticks=[])
ax[0, 0].set_title("Seabed; red = 8 m depth line")
fig.colorbar(im, ax=ax[:, 0], location="bottom", shrink=0.8, label="bed elevation (m NAVD88)")
fig.legend(handles=[mpl.patches.Patch(facecolor=cm.colors[i], label=s) for i, s in ((0, "200 m"), (1, "100 m"), (2, "50 m"), (3, "25 m"), (4, "12.5 m"))],
           loc="outside lower right", ncols=4, title="Cell size")
fig.savefig(HERE / "variants.png", dpi=130)
