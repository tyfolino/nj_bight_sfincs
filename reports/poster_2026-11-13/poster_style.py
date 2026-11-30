"""Shared look for the Rutgers climate poster figures (2026-11-13).

Every figure script does ``from poster_style import apply, save, C`` and calls ``apply()``
before plotting and ``save(fig, "figN_name")`` at the end (300 dpi PNG + vector PDF).

Sizes assume each figure is printed ~10-12 in wide on the poster, read from ~1.5 m:
nothing below 14 pt.
"""

from pathlib import Path

import matplotlib as mpl

OUT = Path(__file__).resolve().parent

import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from nj_sfincs import style as _style  # noqa: E402

#: Okabe-Ito roles, shared with every other figure (nj_sfincs/style.py). "dry" here is the
#: asset-marker role (grey); the map background is C["map_dry"].
C = {**_style.C, "dry": _style.C["site_dry"]}
CMAP_RESIDUAL, CMAP_GROUND, CMAP_DEPTH = (
    _style.CMAP_RESIDUAL,
    _style.CMAP_GROUND,
    _style.CMAP_DEPTH,
)


def apply():
    """SciencePlots journal look, sizes for ~10-12 in wide poster figures."""
    _style.apply("poster")
    mpl.rcParams.update(
        {
            "font.size": 16,
            "axes.titlesize": 20,
            "axes.labelsize": 17,
            "xtick.labelsize": 14,
            "ytick.labelsize": 14,
            "legend.fontsize": 14,
            "lines.linewidth": 2.0,
            "lines.markersize": 7,
            "axes.linewidth": 1.0,
            "xtick.major.size": 6,
            "ytick.major.size": 6,
            "xtick.minor.size": 3,
            "ytick.minor.size": 3,
            "figure.dpi": 100,
            "savefig.bbox": "tight",
        }
    )


def save(fig, stem):
    for ext in ("png", "pdf"):
        fig.savefig(OUT / f"{stem}.{ext}")
    print("wrote", OUT / f"{stem}.png")
