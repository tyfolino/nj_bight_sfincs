"""Shared look for the AGU 2026 validation figures (44 x 44 in poster, panels ~20 in wide).

Figures are drawn AT PRINT SIZE (figsize in inches = printed inches), so a font size in
points here is the printed size: >= 28 pt for anything meant to be read at 2 m. Colours are
the Rutgers poster's Okabe-Ito roles (``reports/poster_2026-11-13/poster_style.py``), so the
two posters read the same way.
"""

from pathlib import Path

import matplotlib as mpl

OUT = Path(__file__).resolve().parent

import sys  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from nj_sfincs import style as _style  # noqa: E402

sys.path.insert(0, str(OUT / "maps"))
from agu_style import POSTER_ROLES, use_poster_font  # noqa: E402

#: the poster's one role table (maps/agu_style.py); "dry" here is the map background of a
#: hit/miss map (C["map_dry"]); markers use site_dry.
C = {**_style.C, **POSTER_ROLES, "dry": _style.C["map_dry"]}

#: poster regions, south to north: (colour, marker); fixed order, shape as well as colour.
_O = _style.OI
REGIONS = {
    "Delaware Bay & River": (_O["purple"], "D"),
    "Cape May to Barnegat Bay": (_O["orange"], "s"),
    "Monmouth shore": (_O["sky"], "o"),
    "Raritan & Lower Bay": (_O["blue"], "v"),
    "Newark Bay & Arthur Kill": (_O["vermillion"], "P"),
    "New York Harbor": (_O["green"], "^"),
}


def apply():
    _style.apply("poster")
    mpl.rcParams.update(
        {
            "font.size": 30,
            "axes.titlesize": 34,
            "axes.labelsize": 34,
            "xtick.labelsize": 30,
            "ytick.labelsize": 30,
            "legend.fontsize": 28,
            "axes.linewidth": 2.0,
            "xtick.major.size": 10,
            "ytick.major.size": 10,
            "xtick.major.width": 2.0,
            "ytick.major.width": 2.0,
            "lines.linewidth": 3.0,
            "figure.dpi": 50,
            "savefig.bbox": "standard",
        }
    )
    use_poster_font()


def save(fig, stem):
    for ext in ("png", "pdf"):
        fig.savefig(OUT / f"{stem}.{ext}", facecolor="white")
    print("wrote", OUT / f"{stem}.png")
