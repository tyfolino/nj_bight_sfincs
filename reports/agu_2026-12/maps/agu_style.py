"""Shared look for the AGU 2026 poster MAP figures (P2, 2026-11-30).

The Rutgers poster's look (``reports/poster_2026-11-13/poster_style.py``: SciencePlots science + no-latex, Okabe-Ito
roles) scaled for a 44 x 44 in poster: figures are drawn at PRINT size, so every font size is the printed size.
``save(fig, stem)`` writes ``reports/agu_2026-12/<stem>.{png,pdf}`` (300 dpi PNG + vector PDF).
"""

from pathlib import Path

import matplotlib as mpl

OUT = Path(__file__).resolve().parents[1]  # reports/agu_2026-12

import sys  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from nj_sfincs import style as _style  # noqa: E402

#: ONE role per colour across the whole poster (user 12-01; Okabe-Ito, colour-blind safe):
#:   blue = the model / modeled water · sky = flood water on land · vermillion = a power site that floods
#:   orange = FEMA only (miss) · purple = model only · green = river inflows · greys = dry / furniture.
#: The forced boundary is BLACK (vermillion means "floods" here); "dry" = the asset-marker grey.
POSTER_ROLES = {"boundary": "#000000", "sandy_2012": _style.OI["vermillion"]}
C = {**_style.C, **POSTER_ROLES, "dry": _style.C["site_dry"]}

#: Source Sans 3 (Adobe, SIL OFL 1.1; fonts/LICENSE.md) = the poster's body font, used in every figure.
FONT = "Source Sans 3"
FONT_DIR = OUT / "fonts"


def use_poster_font():
    from matplotlib import font_manager

    for f in sorted(FONT_DIR.glob("*.ttf")):
        font_manager.fontManager.addfont(str(f))
    mpl.rcParams.update(
        {
            "font.family": "sans-serif",
            "font.sans-serif": [FONT, "DejaVu Sans"],
            "mathtext.fontset": "custom",
            "mathtext.rm": FONT,
            "mathtext.it": f"{FONT}:italic",
            "mathtext.bf": f"{FONT}:bold",
            "axes.unicode_minus": True,
        }
    )
CMAP_RESIDUAL, CMAP_GROUND, CMAP_DEPTH = (
    _style.CMAP_RESIDUAL,
    _style.CMAP_GROUND,
    _style.CMAP_DEPTH,
)
FS = 28  # base printed size (pt); the coordinator asks >= 28 pt at the poster slot sizes (no text below FS)


def apply():
    _style.apply("poster")
    mpl.rcParams.update(
        {
            "font.size": FS,
            "axes.titlesize": FS + 4,
            "axes.labelsize": FS,
            "xtick.labelsize": FS - 2,
            "ytick.labelsize": FS - 2,
            "legend.fontsize": FS,
            "axes.linewidth": 1.2,
            "figure.dpi": 100,
            "savefig.dpi": 300,
            "savefig.bbox": "standard",  # exact figsize = the poster slot (P3 layout)
            "pdf.fonttype": 42,
        }
    )
    use_poster_font()


def save(fig, stem):
    for ext in ("png", "pdf"):
        fig.savefig(OUT / f"{stem}.{ext}")
    print("wrote", OUT / f"{stem}.png")
