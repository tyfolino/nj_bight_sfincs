"""Point / face lookup on an nj3r-family quadtree sfincs.nc (same frame, any refinement). Shared by stage.py, compare.py."""

import netCDF4
import numpy as np

ATTRS = ("x0", "y0", "dx", "dy", "rotation", "nmax", "mmax")


def pack(lev, m, n):
    return (np.asarray(lev, np.int64) << 52) | (np.asarray(m, np.int64) << 26) | np.asarray(n, np.int64)


class Faces:
    """n, m, level are 1-based as in the file; a parent of (n, m) one level up is ((n - 1) // 2 + 1, ...)."""

    def __init__(self, nc):
        with netCDF4.Dataset(nc) as d:
            self.a = {k: float(d.getncattr(k)) for k in ATTRS}
            self.lev, self.n, self.m = (d[k][:].filled(0).astype(np.int64) for k in ("level", "n", "m"))
            self.mask = d["mask"][:].filled(0).astype(int)
            self.x, self.y = d["mesh2d_face_x"][:].filled(np.nan), d["mesh2d_face_y"][:].filled(np.nan)
        key = pack(self.lev, self.m, self.n)
        self.order = np.argsort(key)
        self.key = key[self.order]
        self.nlev = int(self.lev.max())
        self.size = self.a["dx"] / 2.0 ** (self.lev - 1)

    def find(self, lev, m, n):
        """Index of the face (lev, m, n), -1 where the mesh has no such face."""
        k = pack(lev, m, n)
        p = np.minimum(np.searchsorted(self.key, k), self.key.size - 1)
        return np.where(self.key[p] == k, self.order[p], -1)

    def container(self, lev, m, n):
        """Index of the face of THIS mesh that holds cell (lev, m, n): itself or an ancestor; -1 = finer here."""
        out = np.full(np.shape(lev), -1, np.int64)
        for up in range(int(np.max(lev))):
            todo = (out < 0) & (lev - up >= 1)
            out[todo] = self.find(lev[todo] - up, ((m[todo] - 1) >> up) + 1, ((n[todo] - 1) >> up) + 1)
        return out

    def at(self, x, y):
        """Index of the face under each point, -1 off the grid."""
        r = np.deg2rad(self.a["rotation"])
        dx, dy = np.asarray(x, float) - self.a["x0"], np.asarray(y, float) - self.a["y0"]
        u, v = np.cos(r) * dx + np.sin(r) * dy, -np.sin(r) * dx + np.cos(r) * dy
        f = 2.0 ** (self.nlev - 1)
        m, n = np.floor(u / self.a["dx"] * f).astype(np.int64) + 1, np.floor(v / self.a["dy"] * f).astype(np.int64) + 1
        return np.where((m > 0) & (n > 0), self.container(np.full(m.shape, self.nlev), np.maximum(m, 1), np.maximum(n, 1)), -1)
