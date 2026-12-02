"""Light quadtree face count on the FROZEN nj2 mesh, with hydromt's rules (no build, nothing
written): a cell is split when it INTERSECTS a refinement polygon (grid_in_polygon), and a
split cell's 4 edge neighbours must exist at its level (find_lower_level_neighbors, applied
recursively down the levels). Each newly split existing leaf adds 3 faces.

Grid k (k = 1..5) has cells of 200 / 2**(k-1) m: 200, 100, 50, 25, 12.5. split[k] marks the
cells of grid k that are divided; the frozen mesh's levels 1..4 give split[1..3]."""
from pathlib import Path
import numpy as np, xarray as xr, shapely, shapely.affinity
from rasterio import features
from affine import Affine
from scipy import ndimage

ROOT = Path(__file__).resolve().parents[2]
MESH = ROOT / "data" / "frozen_mesh_nj2" / "sfincs.nc"


class QT:
    def __init__(self, kmax=5):
        ds = xr.open_dataset(MESH)
        a = ds.attrs
        self.x0, self.y0, self.dx = a["x0"], a["y0"], a["dx"]
        self.rot = np.deg2rad(a["rotation"])
        self.N, self.M = int(a["nmax"]), int(a["mmax"])
        lev = ds.level.values; n = ds.n.values - 1; m = ds.m.values - 1
        self.nfaces = len(lev)
        self.kmax = kmax
        self.split = {k: np.zeros((self.N << (k - 1), self.M << (k - 1)), bool) for k in range(1, kmax + 1)}
        for L in range(2, lev.max() + 1):  # a face at level L: its ancestors at 1..L-1 are split
            sel = lev == L
            for k in range(1, L):
                s = L - k
                self.split[k][n[sel] >> s, m[sel] >> s] = True
        self.old = {k: v.copy() for k, v in self.split.items()}
        self.lev, self.fn, self.fm = lev, n, m
        ds.close()

    def formula_faces(self, split=None):
        sp = split or self.split
        tot = self.N * self.M
        for k in range(1, self.kmax + 1):
            tot += 3 * int(sp[k].sum())
        return tot

    def to_local(self, geom):
        c, s = np.cos(self.rot), np.sin(self.rot)
        g = shapely.affinity.translate(geom, -self.x0, -self.y0)
        # local X = c x + s y, Y = -s x + c y ; then Y -> -Y for a north-down raster
        return shapely.affinity.affine_transform(g, [c, s, s, -c, 0, 0])

    def raster(self, geom, k):
        d = self.dx / 2 ** (k - 1)
        shp = self.split[k].shape
        g = self.to_local(geom)
        return features.rasterize([(g, 1)], out_shape=shp, transform=Affine(d, 0, 0, 0, -d, 0),
                                  all_touched=True, dtype="uint8").astype(bool)

    def refine(self, geom, level):
        """level = target leaf grid (5 = 12.5 m, 6 = 6.25 m): split grid level-1 cells."""
        self.split[level - 1] |= self.raster(geom, level - 1)

    def balance(self):
        st = ndimage.generate_binary_structure(2, 1)
        for k in range(self.kmax, 1, -1):
            need = ndimage.binary_dilation(self.split[k], structure=st)
            H, W = need.shape
            par = need.reshape(H // 2, 2, W // 2, 2).any(axis=(1, 3))
            self.split[k - 1] |= par

    def delta(self):
        return {k: int((self.split[k] & ~self.old[k]).sum()) for k in self.split}

    def added_faces(self):
        return 3 * sum(self.delta().values())

    def reset(self):
        self.split = {k: v.copy() for k, v in self.old.items()}

    def local_xy(self, k, rows, cols):
        """centre (UTM) of grid-k cells (row = n index from the south)."""
        d = self.dx / 2 ** (k - 1)
        X = (cols + 0.5) * d; Y = (rows + 0.5) * d
        c, s = np.cos(self.rot), np.sin(self.rot)
        return self.x0 + c * X - s * Y, self.y0 + s * X + c * Y
