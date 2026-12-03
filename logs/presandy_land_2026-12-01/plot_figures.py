"""Figures for the pre-Sandy land comparison, from compare_tile.py's *_dec2.npz files.

python -I plot_figures.py <work_dir> <fig_dir> <tile_id> [<tile_id> ...]
"""

import json
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import matplotlib.ticker  # noqa: E402,F401
import numpy as np  # noqa: E402

LABEL = {
    "n40x75_w074x25": "NE NJ: Newark, Elizabeth, Bayonne, Jersey City (nj_northeast_2007)",
    "n41x00_w074x25": "NE NJ: Meadowlands, Kearny (nj_northeast_2007)",
    "n40x00_w074x25": "Ocean Co.: Seaside, Toms River, Island Beach (nj_3coastalcounties_2011)",
    "n40x25_w074x25": "Ocean Co.: Mantoloking, Brick, Pt Pleasant, Lakewood (nj_3coastalcounties_2011)",
    "n39x25_w075x00": "Cape May bay shore: Villas, Reeds Beach, Cape May CH (nj_south_2008)",
    "n39x50_w075x25": "Cumberland: Fortescue, Port Norris (nj_south_2008)",
}
COLORS = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17"]


def load(work, tile):
    z = np.load(Path(work) / f"{tile}_dec2.npz")
    t = z["transform"]
    h, w = z["d"].shape
    ext = [t[2], t[2] + t[0] * w, t[5] + t[4] * h, t[5]]
    return z, ext, t


def tile_map(work, figs, tile):
    z, ext, _ = load(work, tile)
    fig, ax = plt.subplots(1, 3, figsize=(18, 6.6), constrained_layout=True)
    for a, key, title in ((ax[0], "pre", "pre-Sandy NED 1/9\" (as published)"), (ax[1], "cur", "2012 bed land tiers (today)")):
        im = a.imshow(z[key], extent=ext, cmap="cividis", vmin=-1, vmax=12, interpolation="nearest")
        a.set_title(title, fontsize=11)
    fig.colorbar(im, ax=ax[:2], shrink=0.8, label="m NAVD88")
    bg = np.where(z["land"], np.nan, np.where(np.isfinite(z["cur"]), 1.0, np.nan))
    ax[2].imshow(bg, extent=ext, cmap="Greys", vmin=0, vmax=4, interpolation="nearest")
    im2 = ax[2].imshow(z["d"], extent=ext, cmap="RdBu_r", vmin=-1.5, vmax=1.5, interpolation="nearest")
    ax[2].set_title("pre-Sandy minus today, land above MHHW only\n(grey = water / below MHHW, excluded)", fontsize=11)
    fig.colorbar(im2, ax=ax[2], shrink=0.8, label="m (red = pre-Sandy higher)")
    for a in ax:
        a.set_xlabel("lon")
        a.set_aspect(1 / np.cos(np.radians(np.mean(ext[2:]))))
    ax[0].set_ylabel("lat")
    fig.suptitle(LABEL.get(tile, tile), fontsize=13)
    fig.savefig(Path(figs) / f"map_{tile}.png", dpi=110)
    plt.close(fig)


def hist(work, figs, tiles):
    fig, ax = plt.subplots(figsize=(9, 5), constrained_layout=True)
    bins = np.linspace(-2, 2, 161)
    for i, tile in enumerate(tiles):
        z, _, _ = load(work, tile)
        d = z["d"][np.isfinite(z["d"])]
        h, e = np.histogram(d, bins=bins, density=True)
        ax.plot(0.5 * (e[1:] + e[:-1]), h, color=COLORS[i % 6], lw=2, label=LABEL.get(tile, tile).split(" (")[0])
    ax.axvline(0, color="#888", lw=1)
    ax.set_xlabel("pre-Sandy minus today's 2012-bed land (m), land above MHHW")
    ax.set_ylabel("density")
    ax.set_yscale("log")
    ax.set_ylim(1e-3, None)
    ax.legend(fontsize=8, frameon=False)
    ax.grid(alpha=0.25)
    fig.savefig(Path(figs) / "hist_all.png", dpi=120)
    plt.close(fig)


def zoom(work, figs, tile, box, name, profile_lat=None):
    """box = (lon0, lon1, lat0, lat1)."""
    z, ext, t = load(work, tile)
    c0 = int((box[0] - t[2]) / t[0])
    c1 = int((box[1] - t[2]) / t[0])
    r0 = int((box[3] - t[5]) / t[4])
    r1 = int((box[2] - t[5]) / t[4])
    H, Wd = z["d"].shape
    c0, c1, r0, r1 = max(c0, 0), min(c1, Wd), max(r0, 0), min(r1, H)
    sub = {k: z[k][r0:r1, c0:c1] for k in ("pre", "cur", "d", "land", "src")}
    e = [t[2] + c0 * t[0], t[2] + c1 * t[0], t[5] + r1 * t[4], t[5] + r0 * t[4]]
    n = 4 if profile_lat is not None else 3
    fig, ax = plt.subplots(1, n, figsize=(5.2 * n, 5.6), constrained_layout=True)
    for a, k, ti in ((ax[0], "pre", "pre-Sandy"), (ax[1], "cur", "today's 2012-bed land tiers")):
        im = a.imshow(sub[k], extent=e, cmap="cividis", vmin=-1, vmax=6, interpolation="nearest")
        a.set_title(ti)
    fig.colorbar(im, ax=ax[:2], shrink=0.8, label="m NAVD88")
    im2 = ax[2].imshow(sub["pre"] - sub["cur"], extent=e, cmap="RdBu_r", vmin=-2, vmax=2, interpolation="nearest")
    ax[2].set_title("pre minus today (all pixels)")
    fig.colorbar(im2, ax=ax[2], shrink=0.8, label="m")
    asp = 1 / np.cos(np.radians(np.mean(box[2:])))
    for a in ax:
        a.xaxis.set_major_locator(matplotlib.ticker.MaxNLocator(4))
        a.tick_params(labelsize=7)
    for a in ax[:3]:
        a.set_aspect(asp)
    if profile_lat is not None:
        r = int((profile_lat - e[3]) / t[4])  # row within the clipped window
        lon = e[0] + (np.arange(sub["pre"].shape[1]) + 0.5) * t[0]
        for a in ax[:3]:
            a.axhline(profile_lat, color="#f47230", lw=1)
        ax[3].plot(lon, sub["pre"][r], color="#257de0", lw=2, label="pre-Sandy")
        ax[3].plot(lon, sub["cur"][r], color="#f47230", lw=2, label="today's 2012 bed land")
        srcs = sub["src"][r]
        ax[3].set_title(f"profile at lat {profile_lat}")
        ax[3].set_xlabel("lon")
        ax[3].set_ylabel("m NAVD88")
        ax[3].grid(alpha=0.25)
        ax[3].legend(frameon=False, fontsize=8)
        y0 = ax[3].get_ylim()[0]
        cmap = {1: "#00b894", 3: "#888888", 4: "#ee7fac"}
        for code, col in cmap.items():
            m = srcs == code
            ax[3].scatter(lon[m], np.full(m.sum(), y0 + 0.1), s=2, color=col, label=None)
        ax[3].text(0.02, 0.02, "strip: today's source (green NCMP 2010, grey CUDEM, pink NJ 10 ft)",
                   transform=ax[3].transAxes, fontsize=7)
    fig.suptitle(name)
    fig.savefig(Path(figs) / f"zoom_{name.split(':')[0].replace(' ', '_').lower()}.png", dpi=120)
    plt.close(fig)


if __name__ == "__main__":
    work, figs, *tiles = sys.argv[1:]
    Path(figs).mkdir(parents=True, exist_ok=True)
    zooms = json.loads(Path(__file__).with_name("zooms.json").read_text())
    for tile in tiles:
        tile_map(work, figs, tile)
        for zz in zooms.get(tile, []):
            zoom(work, figs, tile, zz["box"], zz["name"], zz.get("profile_lat"))
    hist(work, figs, tiles)
