"""AGU poster: where the model floods vs FEMA's mapped Sandy surge, on NORMALLY-DRY NJ land.

    python reports/agu_2026-12/fig_validation_fema.py [--tag rainoff|rainon]  (poster = rainoff, user 12-01)  (light: reads a tif)

Reads the class raster written by ``scores/motf_dry.py`` (MOTF 15 m lattice, north-up; the
model was sampled through the rotated bed's affine there). Scored = normally-dry land
(``normal_surface.normally_dry``: not mapped water, not a lake pool, ground >= MHHW) that
the model simulated, inside New Jersey, where FEMA's grid has data (the scorer's screens).
Normally-wet scored land (marsh / flats below MHHW) is drawn as water and not counted.

Overview: categorical block reduction (never bilinear, ``decimate``); insets at the full
15 m. No scores drawn on the figure (user 12-01). Print size 15.6 x 9.1 in (the poster slot).
"""

import argparse
import json
import sys
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import rasterio
from matplotlib.colors import ListedColormap
from matplotlib.patches import Patch, Rectangle
from pyproj import Transformer

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from fig_validation_style import C, apply, save  # noqa: E402

# display codes
BLANK, WATER, NOTJUDGED, DRY, HIT, MISS, FALSE = range(7)
COLOURS = ["#FFFFFF", C["water"], C["grey"], C["dry"], C["hit"], C["miss"], C["false"]]

# inset boxes: (label, title, lon0, lon1, lat0, lat1)
INSETS = [
    ("A", "Hoboken, Jersey City, Newark Bay", -74.175, -74.015, 40.655, 40.765),
    ("B", "Barnegat Bay, Long Beach Island", -74.27, -74.07, 39.62, 39.78),
]


def to_display(cls):
    d = np.full(cls.shape, BLANK, np.uint8)
    d[(cls == 5) | (cls >= 11)] = WATER  # water, and normally-wet land (not scored)
    d[cls == 7] = NOTJUDGED
    d[cls == 4] = DRY
    d[cls == 1] = HIT
    d[cls == 2] = MISS
    d[cls == 3] = FALSE
    return d


def decimate(d, f, flood_share=0.25):
    """Categorical block reduction: commonest flood class when flood classes cover
    >= ``flood_share`` of the block, else commonest background class."""
    H, W = (d.shape[0] // f) * f, (d.shape[1] // f) * f
    b = d[:H, :W].reshape(H // f, f, W // f, f)
    cnt = np.stack([(b == k).sum(axis=(1, 3)) for k in range(7)])
    fl = cnt[[HIT, MISS, FALSE]]
    bg = cnt[[BLANK, WATER, NOTJUDGED, DRY]]
    best_f = np.array([HIT, MISS, FALSE])[fl.argmax(0)]
    best_b = np.array([BLANK, WATER, NOTJUDGED, DRY])[bg.argmax(0)]
    return np.where(fl.sum(0) >= flood_share * f * f, best_f, best_b).astype(np.uint8)


def box_rc(tr, crs, lo0, lo1, la0, la1):
    t = Transformer.from_crs(4326, crs, always_xy=True)
    xs, ys = t.transform([lo0, lo1, lo0, lo1], [la0, la0, la1, la1])
    inv = ~tr
    cols, rows = zip(*(inv * (x, y) for x, y in zip(xs, ys)))
    return (
        int(min(rows)),
        int(np.ceil(max(rows))),
        int(min(cols)),
        int(np.ceil(max(cols))),
    )


def csi(d):
    n = np.bincount(d.ravel(), minlength=7)
    h, m, f = int(n[HIT]), int(n[MISS]), int(n[FALSE])
    return h / (h + m + f) if h + m + f else float("nan"), (h, m, f)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tag", default="rainoff")  # user 12-01: the poster shows rain-off
    ap.add_argument("--stem", default="fig_validation_fema")
    a = ap.parse_args()
    with rasterio.open(HERE / f"scores/motf_class_{a.tag}.tif") as r:
        cls, tr, crs = r.read(1), r.transform, r.crs
    js = json.loads((HERE / f"scores/motf_{a.tag}.json").read_text())
    d = to_display(cls)
    del cls
    c_all, (h, m, f) = csi(d)
    ref = js["dry_rule"]
    assert abs(c_all - ref["csi"]) < 1e-9, (
        c_all,
        ref["csi"],
    )  # the raster IS the score

    apply()
    W, H = 15.6, 9.1  # the poster slot (12-01 academic layout)
    fig = plt.figure(figsize=(W, H))
    cmap = ListedColormap(COLOURS)
    kw = dict(cmap=cmap, vmin=-0.5, vmax=6.5, interpolation="nearest")

    # overview: crop to scored / judged ground + margin
    keep = d >= NOTJUDGED
    rows, cols = np.where(keep.any(1))[0], np.where(keep.any(0))[0]
    pad = 100
    r0, r1 = max(rows[0] - pad, 0), min(rows[-1] + pad, d.shape[0])
    c0, c1 = max(cols[0] - pad, 0), min(cols[-1] + pad, d.shape[1])
    fd = 6
    ov = decimate(d[r0:r1, c0:c1], fd)
    oh_in = H - 0.2
    ow_in = oh_in * (c1 - c0) / (r1 - r0)
    ax0 = fig.add_axes([0.05 / W, 0.1 / H, ow_in / W, oh_in / H])
    ax0.imshow(ov, **kw, extent=(c0, c0 + ov.shape[1] * fd, r0 + ov.shape[0] * fd, r0))
    ax0.set_xlim(c0, c1)
    ax0.set_ylim(r1, r0)
    ax0.set_axis_off()
    km = 1000 / tr.a
    xb, yb = c0 + 0.52 * (c1 - c0), r0 + 0.975 * (r1 - r0)
    ax0.plot([xb, xb + 20 * km], [yb, yb], color="k", lw=6, solid_capstyle="butt")
    ax0.text(
        xb + 10 * km,
        yb - 0.012 * (r1 - r0),
        "20 km",
        ha="center",
        va="bottom",
        fontsize=26,
    )

    # right block: two insets side by side, legend (12-01, user: no headline numbers; the map
    # tells the story -- FEMA's surge-only map is not like-for-like with a compound model)
    x_r = (0.05 + ow_in + 0.35) / W
    w_r = 1 - x_r - 0.1 / W
    gap_in = 0.3
    iw_in = (w_r * W - gap_in) / 2
    ihs = []
    for _, _, lo0, lo1, la0, la1 in INSETS:
        q0, q1, k0, k1 = box_rc(tr, crs, lo0, lo1, la0, la1)
        ihs.append(iw_in * (q1 - q0) / (k1 - k0))
    leg_h = 2.3  # three legend rows at 26 pt
    top_in = (
        H / 2 + (max(ihs) + 0.45 + leg_h) / 2
    )  # insets + legend centred as one block
    for i, (lab, title, lo0, lo1, la0, la1) in enumerate(INSETS):
        rr0, rr1, cc0, cc1 = box_rc(tr, crs, lo0, lo1, la0, la1)
        ax0.add_patch(
            Rectangle((cc0, rr0), cc1 - cc0, rr1 - rr0, fill=False, ec="k", lw=3)
        )
        ax0.text(
            cc0 - 40,
            (rr0 + rr1) / 2,
            lab,
            fontsize=32,
            fontweight="bold",
            va="center",
            ha="right",
        )
        ih_in = iw_in * (rr1 - rr0) / (cc1 - cc0)
        ax = fig.add_axes(
            [x_r + i * (iw_in + gap_in) / W, (top_in - ih_in) / H, iw_in / W, ih_in / H]
        )
        sub = d[rr0:rr1, cc0:cc1]
        ax.imshow(sub, **kw, extent=(cc0, cc1, rr1, rr0))
        ax.set_xticks([])
        ax.set_yticks([])
        ax.minorticks_off()
        ax.set_aspect("equal")
        for sp in ax.spines.values():
            sp.set_visible(True)
            sp.set_linewidth(2.5)
        ax.text(
            0.03,
            0.97,
            lab,
            transform=ax.transAxes,
            fontsize=32,
            fontweight="bold",
            va="top",
            ha="left",
            bbox=dict(boxstyle="square,pad=0.15", fc="white", ec="none", alpha=0.9),
        )
        kmi = 1000 / tr.a
        xb, yb = cc0 + 0.06 * (cc1 - cc0), rr0 + 0.93 * (rr1 - rr0)
        ax.plot([xb, xb + 2 * kmi], [yb, yb], color="k", lw=5, solid_capstyle="butt")
        ax.text(
            xb + kmi,
            yb - 0.025 * (rr1 - rr0),
            "2 km",
            ha="center",
            va="bottom",
            fontsize=22,
            bbox=dict(boxstyle="square,pad=0.1", fc="white", ec="none", alpha=0.85),
        )

    handles = [
        Patch(fc=C["hit"], label="Both flooded"),
        Patch(fc=C["miss"], label="FEMA only"),
        Patch(fc=C["false"], label="Model only"),
        Patch(fc=C["dry"], ec="0.6", lw=1, label="Both dry"),
        Patch(fc=C["water"], label="Water & tidal marsh"),
        Patch(fc=C["grey"], label="Outside NJ (no FEMA data)"),
    ]
    fig.legend(
        handles=handles,
        loc="upper left",
        bbox_to_anchor=(x_r, (top_in - max(ihs) - 0.45) / H),
        ncol=2,
        fontsize=26,
        frameon=False,
        handlelength=1.2,
        handleheight=1.0,
        labelspacing=0.4,
        columnspacing=1.0,
        borderaxespad=0,
    )
    save(fig, a.stem)
    print(
        f"[{a.tag}] CSI {ref['csi']:.4f} POD {ref['pod']:.4f} FAR {ref['far']:.4f}; "
        f"km2 hit {ref['hit_km2']:.0f} miss {ref['miss_km2']:.0f} fa {ref['fa_km2']:.0f}; "
        "insets: " + ", ".join(INSETS[i][0] for i in range(len(INSETS)))
    )


if __name__ == "__main__":
    main()
