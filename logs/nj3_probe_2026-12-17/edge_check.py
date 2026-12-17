"""After the nj3 mesh probe: (1) no active face on the padded frame's far edge; (2) the
faces nj2 had and nj3 lacks all lie at the A12 strips (nothing else moved); (3) counts by level.

    python edge_check.py <nj3 domain_dryrun.npz> <nj2 frozen sfincs.nc> <refinement_nj3.geojson>
"""
import sys

import geopandas as gpd
import numpy as np
import shapely
import xugrid as xu

npz, nj2_nc, ref = sys.argv[1:4]
d = np.load(npz)
x, y, m = d["x"], d["y"], d["mask"]
lev = d["level"] if "level" in d else None
ds = xu.open_dataset(nj2_nc)
a = ds.attrs
x0, y0, dx, rot = float(a["x0"]), float(a["y0"]), float(a["dx"]), float(a["rotation"])
mmax, nmax = int(a["mmax"]), int(a["nmax"])
r = np.deg2rad(rot)


def frame_uv(x, y):
    return ((x - x0) * np.cos(r) + (y - y0) * np.sin(r),
            -(x - x0) * np.sin(r) + (y - y0) * np.cos(r))


print(f"nj2 frame: x0 {x0} y0 {y0} dx {dx} rot {rot} mmax {mmax} nmax {nmax}")
if lev is not None:
    size = dx / 2.0 ** (lev.astype(float) - lev.min())
    u, v = frame_uv(x, y)
    act = m > 0
    for name, edge, coord in (("m", mmax, u), ("n", nmax, v)):
        outer = coord + size / 2
        print(f"active faces touching nj2's {name}={name}max edge: "
              f"{int((act & (outer >= edge * dx - 0.01)).sum())}; touching nj3's "
              f"{name}max+1 edge: {int((act & (outer >= (edge + 1) * dx - 0.01)).sum())}")
    print("nj3 faces by level:", {int(k): int((lev == k).sum()) for k in np.unique(lev)})

g2 = ds.ugrid.grid
xy2 = g2.face_coordinates
lev2 = ds["level"].values if "level" in ds else None
if lev2 is not None:
    print("nj2 faces by level:", {int(k): int((lev2 == k).sum()) for k in np.unique(lev2)})
key = lambda X, Y: set(zip(np.round(X, 2), np.round(Y, 2)))  # noqa: E731
s3 = key(x, y)
gone = [(px, py) for px, py in zip(np.round(xy2[:, 0], 2), np.round(xy2[:, 1], 2))
        if (px, py) not in s3]
print(f"nj2 faces absent from nj3: {len(gone):,} of {len(xy2):,}")
if gone:
    band = gpd.read_file(ref)
    band = band[band["refinement_level"] == 4].union_all()
    gp = shapely.points(np.array(gone))
    dist = shapely.distance(band, gp)
    print(f"  distance of those to the A12 band (m): p50 {np.median(dist):.0f} "
          f"p99 {np.percentile(dist, 99):.0f} max {dist.max():.0f}; > 400 m: "
          f"{int((dist > 400).sum())}")
