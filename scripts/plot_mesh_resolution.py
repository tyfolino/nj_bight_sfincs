"""Side-by-side map of cell size in two meshes (default: Model 2.1 left, Model 3.0 right).

    python scripts/plot_mesh_resolution.py [--out reports/figures/mesh_resolution_v21_v30]

Only cells the flow model computes are drawn (`mask` > 0); one colour per cell size, the
same in both panels. Every map pixel shows the cell under its centre. Style: matplotlib's
bundled `seaborn-v0_8-ticks`; colours: matplotlib's viridis (colour-blind safe); coastline:
GSHHG full resolution (Wessel & Smith 1996), state lines: Natural Earth 1:10m, both through
cartopy. About a minute on any node.
"""

import argparse
from pathlib import Path

import cartopy.crs as ccrs
import cartopy.feature as cfeature
import matplotlib as mpl

mpl.use("Agg")
import matplotlib.pyplot as plt
import netCDF4 as nc
import numpy as np
from matplotlib.patches import Patch

ROOT = Path(__file__).resolve().parents[1]
MESHES = {
    "Model 2.1": ROOT / "experiments/nj2w_bed2012_final/_template_sealed/sfincs.nc",
    "Model 3.0": ROOT / "data/frozen_mesh_nj3r/sfincs.nc",
}
SIZES = [200.0, 100.0, 50.0, 25.0, 12.5]
UTM = ccrs.UTM(18)
PAD, PX = 12_000.0, 60.0  # margin and map pixel, m


class Mesh:
    def __init__(self, path):
        d = nc.Dataset(path)
        d.set_auto_mask(False)
        self.x0, self.y0, self.dx, self.dy, self.rot = (
            float(d.getncattr(a)) for a in ("x0", "y0", "dx", "dy", "rotation")
        )
        self.nmax, self.mmax = int(d.getncattr("nmax")), int(d.getncattr("mmax"))
        lev, n, m = (np.asarray(d[v][:]).astype("i8") for v in ("level", "n", "m"))
        on = np.asarray(d["mask"][:]) > 0
        self.x = np.asarray(d["mesh2d_face_x"][:])[on]
        self.y = np.asarray(d["mesh2d_face_y"][:])[on]
        self.lev = lev[on]
        self.cells = {}  # level -> boolean lookup over that level's own lattice
        for v in np.unique(self.lev):
            f = 2 ** (v - 1)
            a = np.zeros((self.nmax * f + 1, self.mmax * f + 1), bool)
            q = self.lev == v
            a[n[on][q] - 1, m[on][q] - 1] = True
            self.cells[int(v)] = a
        # the lattice rule must send every cell centre back to its own cell
        i = np.random.default_rng(0).integers(0, len(self.x), 200_000)
        assert (self.sample(self.x[i], self.y[i]) == self.lev[i]).all()

    def sample(self, x, y):
        """Level of the computed cell holding each point; 0 where there is none."""
        c, s = np.cos(np.radians(self.rot)), np.sin(np.radians(self.rot))
        u = ((x - self.x0) * c + (y - self.y0) * s) / self.dx
        w = (-(x - self.x0) * s + (y - self.y0) * c) / self.dy
        out = np.zeros(np.shape(x), "u1")
        ok = (u >= 0) & (w >= 0) & (u < self.mmax) & (w < self.nmax)
        for v, a in self.cells.items():
            f = 2 ** (v - 1)
            hit = a[(w[ok] * f).astype("i8"), (u[ok] * f).astype("i8")]
            t = out[ok]
            t[hit] = v
            out[ok] = t
        return out

    def share(self):
        """Per level: number of cells and percent of the computed area."""
        k = np.array([(self.lev == i + 1).sum() for i in range(len(SIZES))])
        area = k * np.array(SIZES) ** 2
        return k, 100 * area / area.sum(), area.sum() / 1e6


def label(size, k, pct):
    if k == 0:
        return f"{size:g} m   not used"
    num = f"{k / 1e6:.2f} M" if k >= 1e6 else f"{k / 1e3:.0f} k"
    return f"{size:g} m   {num} cells, {pct:.{1 if pct < 1 else 0}f}% of area"


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--out", default="reports/figures/mesh_resolution_v21_v30")
    out = ROOT / ap.parse_args().out
    M = {k: Mesh(p) for k, p in MESHES.items()}
    ext = [
        min(q.x.min() for q in M.values()) - PAD,
        max(q.x.max() for q in M.values()) + PAD,
        min(q.y.min() for q in M.values()) - PAD,
        max(q.y.max() for q in M.values()) + PAD,
    ]
    coast = cfeature.GSHHSFeature(scale="full", levels=[1])
    borders = cfeature.NaturalEarthFeature(
        "cultural", "admin_1_states_provinces_lines", "10m"
    )
    X, Y = np.meshgrid(
        np.arange(ext[0] + PX / 2, ext[1], PX), np.arange(ext[3] - PX / 2, ext[2], -PX)
    )
    colours = plt.get_cmap("viridis_r")(np.linspace(0.04, 1.0, len(SIZES)))
    cmap = mpl.colors.ListedColormap(colours)
    plt.style.use("seaborn-v0_8-ticks")
    fig, axs = plt.subplots(
        1, 2, figsize=(11, 8.9), subplot_kw={"projection": UTM}, layout="constrained"
    )
    for ax, (name, q) in zip(axs, M.items(), strict=True):
        ax.set_extent(ext, crs=UTM)
        ax.set_facecolor("#eef2f5")
        ax.add_feature(coast, facecolor="#dddddd", edgecolor="none", zorder=0)
        im = q.sample(X, Y)
        ax.imshow(
            np.ma.masked_equal(im, 0),
            extent=(ext[0], X[0, -1] + PX / 2, Y[-1, 0] - PX / 2, ext[3]),
            transform=UTM,
            cmap=cmap,
            vmin=0.5,
            vmax=len(SIZES) + 0.5,
            interpolation="nearest",
            zorder=2,
        )
        ax.add_feature(
            borders, facecolor="none", edgecolor="#555555", linewidth=0.5, zorder=3
        )
        ax.add_feature(
            coast, facecolor="none", edgecolor="black", linewidth=0.35, zorder=4
        )
        gl = ax.gridlines(draw_labels=True, linewidth=0.3, color="#888888", alpha=0.5)
        gl.top_labels = gl.right_labels = False
        gl.left_labels = ax is axs[0]
        gl.xlocator = mpl.ticker.MultipleLocator(1)
        gl.ylocator = mpl.ticker.MultipleLocator(0.5)
        k, pct, km2 = q.share()
        print(
            name, dict(zip(SIZES, k.tolist(), strict=True)), pct.round(1), f"{km2:.0f}"
        )
        ax.set_title(
            f"{name}\n{k.sum() / 1e6:.2f} million cells, {km2:,.0f} km²", fontsize=13
        )
        ax.legend(
            handles=[
                Patch(facecolor=c, edgecolor="#444444", linewidth=0.4, label=label(*t))
                for c, *t in zip(colours, SIZES, k, pct, strict=True)
            ],
            title="Cell size",
            loc="lower right",
            frameon=True,
            framealpha=0.95,
            fontsize=9,
            title_fontsize=10,
        )
    out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(f"{out}.png", dpi=250, bbox_inches="tight", pad_inches=0.1)
    print(f"{out}.png")


if __name__ == "__main__":
    main()
